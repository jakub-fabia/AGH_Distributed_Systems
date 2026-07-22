package notifications.server.generator;

import com.google.protobuf.Timestamp;
import notifications.server.registry.Subscriber;
import notifications.server.registry.SubscriberRegistry;
import notifications.v1.EventCategory;
import notifications.v1.EventNotification;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Random;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class EventGenerator {
    private static final Logger log = LoggerFactory.getLogger(EventGenerator.class);

    private static final Duration TICK = Duration.ofSeconds(2);

    private static final long STARTS_AT_MIN_OFFSET_SEC = Duration.ofDays(1).toSeconds();
    private static final long STARTS_AT_MAX_OFFSET_SEC = Duration.ofDays(365).toSeconds();

    public static final List<String> KNOWN_CITIES = List.of(
            "Krakow", "Warszawa", "Gdansk", "Wroclaw", "Poznan"
    );

    private static final Venue[] VENUES = new Venue[] {
            new Venue("Krakow",   "Rynek Glowny"),
            new Venue("Krakow",   "AGH Campus"),
            new Venue("Warszawa", "Palac Kultury"),
            new Venue("Warszawa", "Stadion Narodowy"),
            new Venue("Gdansk",   "Dlugi Targ"),
            new Venue("Wroclaw",  "Rynek"),
            new Venue("Poznan",   "Stary Browar"),
    };

    private static final String[] TITLES = new String[] {
            "Open-air concert",
            "Tech meetup",
            "5K community run",
            "Startup pitch night",
            "Cultural festival",
            "Neighborhood cleanup",
    };

    public static final List<String> KNOWN_TAGS = List.of(
            "outdoor", "family-friendly", "free", "registration-required", "evening", "weekend"
    );

    private static final EventCategory[] CATEGORIES = new EventCategory[] {
            EventCategory.EVENT_CATEGORY_SPORTS,
            EventCategory.EVENT_CATEGORY_CULTURE,
            EventCategory.EVENT_CATEGORY_TECH,
            EventCategory.EVENT_CATEGORY_COMMUNITY,
    };

    private final SubscriberRegistry registry;
    private final AtomicLong seqCounter = new AtomicLong(0);
    private final Random rng = new Random();
    private final ScheduledExecutorService scheduler;
    private int catIdx = 0;

    public EventGenerator(SubscriberRegistry registry) {
        this.registry = registry;
        this.scheduler = Executors.newSingleThreadScheduledExecutor(r -> {
            Thread t = new Thread(r, "event-generator");
            t.setDaemon(true);
            return t;
        });
    }

    public void start() {
        scheduler.scheduleAtFixedRate(this::tickSafe, 1, TICK.toSeconds(), TimeUnit.SECONDS);
        log.info("event-generator started (tick={}s)", TICK.toSeconds());
    }

    public void shutdown() {
        scheduler.shutdownNow();
    }

    private void tickSafe() {
        try {
            tick();
        } catch (Throwable t) {
            log.error("event-generator tick failed", t);
        }
    }

    private void tick() {
        EventNotification event = synthesizeEvent();
        int delivered = 0;
        for (Subscriber s : registry.snapshot()) {
            Subscriber.Filter f = s.filter();
            if (f == null) continue;
            if (!Subscriber.Filter.matches(f, event)) continue;
            int bufSize = s.record(event);
            delivered++;
            log.debug("generator: delivered seq={} -> token={} bufferSize={}",
                    event.getSeq(), SubscriberRegistry.tokenPrefix(s.token()), bufSize);
        }
        log.info("generator: produced seq={} delivered={}/{} category={} city={} venue={} tags={}",
                event.getSeq(), delivered, registry.size(), event.getCategory(),
                event.getCity(), event.getVenue(), event.getTagsList());
    }

    private EventNotification synthesizeEvent() {
        long seq = seqCounter.incrementAndGet();
        EventCategory cat = CATEGORIES[catIdx];
        catIdx = (catIdx + 1) % CATEGORIES.length;
        Venue v = VENUES[rng.nextInt(VENUES.length)];
        String title = TITLES[rng.nextInt(TITLES.length)];
        int tagCount = 1 + rng.nextInt(2);
        String t1 = KNOWN_TAGS.get(rng.nextInt(KNOWN_TAGS.size()));
        EventNotification.Builder b = EventNotification.newBuilder()
                .setSeq(seq)
                .setIssuedAt(now())
                .setEventId(UUID.randomUUID().toString())
                .setTitle(title)
                .setDescription(title + " @ " + v.venue + ", " + v.city)
                .setCategory(cat)
                .setCity(v.city)
                .setVenue(v.venue)
                .setStartsAt(Timestamp.newBuilder()
                        .setSeconds(randomStartsAtEpochSec())
                        .build())
                .addTags(t1);
        if (tagCount == 2) {
            String t2 = KNOWN_TAGS.get(rng.nextInt(KNOWN_TAGS.size()));
            if (!t2.equals(t1)) b.addTags(t2);
        }
        return b.build();
    }

    private long randomStartsAtEpochSec() {
        long range = STARTS_AT_MAX_OFFSET_SEC - STARTS_AT_MIN_OFFSET_SEC;
        long offset = STARTS_AT_MIN_OFFSET_SEC + rng.nextLong(range);
        return Instant.now().getEpochSecond() + offset;
    }

    private static Timestamp now() {
        Instant i = Instant.now();
        return Timestamp.newBuilder().setSeconds(i.getEpochSecond()).setNanos(i.getNano()).build();
    }

    private record Venue(String city, String venue) {}
}
