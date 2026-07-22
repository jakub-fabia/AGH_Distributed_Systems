package notifications.server.registry;

import com.google.protobuf.Timestamp;
import notifications.v1.EventCategory;
import notifications.v1.EventNotification;
import notifications.v1.SubscribeRequest;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.EnumSet;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.atomic.AtomicReference;

public final class Subscriber {
    public static final int BUFFER_CAPACITY = 1000;
    public static final int LIVE_QUEUE_CAPACITY = 1000;

    private final String token;

    private final Deque<EventNotification> buffer = new ArrayDeque<>(BUFFER_CAPACITY);
    private final LinkedBlockingQueue<EventNotification> liveQueue = new LinkedBlockingQueue<>(LIVE_QUEUE_CAPACITY);

    private volatile long lastSeenMs;

    private volatile Filter filter;

    private final AtomicReference<Runnable> activeCancelHandle = new AtomicReference<>();

    public Subscriber(String token) {
        this.token = token;
        this.lastSeenMs = System.currentTimeMillis();
    }

    public String token() {
        return token;
    }

    public long lastSeenMs() {
        return lastSeenMs;
    }

    public void touch() {
        lastSeenMs = System.currentTimeMillis();
    }

    public Filter filter() {
        return filter;
    }

    public void updateFilter(SubscribeRequest req) {
        this.filter = Filter.from(req);
    }

    public LinkedBlockingQueue<EventNotification> liveQueue() {
        return liveQueue;
    }

    public synchronized int record(EventNotification event) {
        if (buffer.size() >= BUFFER_CAPACITY) {
            buffer.pollFirst();
        }
        buffer.addLast(event);
        liveQueue.offer(event); // non-blocking;
        return buffer.size();
    }

    public Runnable swapCancelHandle(Runnable newHandle) {
        return activeCancelHandle.getAndSet(newHandle);
    }

    public void clearCancelHandle(Runnable expected) {
        activeCancelHandle.compareAndSet(expected, null);
    }

    public synchronized void drainLiveQueue() {
        liveQueue.clear();
    }

    public synchronized List<EventNotification> replaySnapshot(long afterSeq) {
        List<EventNotification> out = new ArrayList<>(buffer.size());
        for (EventNotification e : buffer) {
            if (e.getSeq() > afterSeq && Filter.matches(filter, e)) {
                out.add(e);
            }
        }
        return out;
    }

    public synchronized int bufferSize() {
        return buffer.size();
    }

    public static final class Filter {
        public final EnumSet<EventCategory> categories; // required, validated upstream
        public final Set<String> tags;                  // empty == no tag filter
        public final Set<String> cities;                // required, validated upstream
        public final long startsAfterEpochSec;          // unset == Long.MIN_VALUE
        public final long startsBeforeEpochSec;         // unset == Long.MAX_VALUE

        private Filter(EnumSet<EventCategory> categories, Set<String> tags, Set<String> cities,
                       long startsAfterEpochSec, long startsBeforeEpochSec) {
            this.categories = categories;
            this.tags = tags;
            this.cities = cities;
            this.startsAfterEpochSec = startsAfterEpochSec;
            this.startsBeforeEpochSec = startsBeforeEpochSec;
        }

        public static Filter from(SubscribeRequest req) {
            EnumSet<EventCategory> cats = EnumSet.noneOf(EventCategory.class);
            cats.addAll(req.getCategoriesList());
            Set<String> tags = new HashSet<>(req.getTagsList());
            Set<String> cities = new HashSet<>();
            for (String c : req.getCitiesList()) {
                if (c != null && !c.isBlank()) cities.add(c.trim().toLowerCase());
            }
            long after = req.hasStartsAfter() ? req.getStartsAfter().getSeconds() : Long.MIN_VALUE;
            long before = req.hasStartsBefore() ? req.getStartsBefore().getSeconds() : Long.MAX_VALUE;
            return new Filter(cats, tags, cities, after, before);
        }

        public static boolean matches(Filter f, EventNotification e) {
            if (f == null) return false;
            if (!f.categories.contains(e.getCategory())) return false;
            if (!f.tags.isEmpty()) {
                boolean anyTag = false;
                for (String t : e.getTagsList()) {
                    if (f.tags.contains(t)) { anyTag = true; break; }
                }
                if (!anyTag) return false;
            }
            if (!f.cities.contains(e.getCity().toLowerCase())) return false;
            if (e.hasStartsAt()) {
                Timestamp ts = e.getStartsAt();
                if (ts.getSeconds() < f.startsAfterEpochSec) return false;
                if (ts.getSeconds() > f.startsBeforeEpochSec) return false;
            }
            return true;
        }
    }
}
