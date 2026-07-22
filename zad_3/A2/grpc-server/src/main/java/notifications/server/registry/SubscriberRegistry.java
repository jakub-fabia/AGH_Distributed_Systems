package notifications.server.registry;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.time.Duration;
import java.util.Collection;
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class SubscriberRegistry {
    private static final Logger log = LoggerFactory.getLogger(SubscriberRegistry.class);

    private final ConcurrentHashMap<String, Subscriber> subscribers = new ConcurrentHashMap<>();
    private final Duration ttl;

    public SubscriberRegistry(Duration ttl) {
        this.ttl = ttl;
    }

    public Subscriber getOrCreate(String token) {
        return subscribers.computeIfAbsent(token, Subscriber::new);
    }

    public Subscriber get(String token) {
        return subscribers.get(token);
    }

    public Subscriber remove(String token) {
        return subscribers.remove(token);
    }

    public Collection<Subscriber> snapshot() {
        return subscribers.values();
    }

    public int size() {
        return subscribers.size();
    }

    /** Removes subscribers whose lastSeen is older than the TTL. */
    public void reapExpired() {
        long cutoff = System.currentTimeMillis() - ttl.toMillis();
        int before = subscribers.size();
        Iterator<Map.Entry<String, Subscriber>> it = subscribers.entrySet().iterator();
        while (it.hasNext()) {
            Map.Entry<String, Subscriber> e = it.next();
            Subscriber s = e.getValue();
            if (s.lastSeenMs() < cutoff) {
                it.remove();
                log.info("ttl-reaper: evicted token={} (lastSeen age={}ms bufferSize={})",
                        tokenPrefix(s.token()),
                        System.currentTimeMillis() - s.lastSeenMs(),
                        s.bufferSize());
            }
        }
        int after = subscribers.size();
        if (before != after) {
            log.info("ttl-reaper: size {} -> {}", before, after);
        }
    }

    public static String tokenPrefix(String token) {
        if (token == null || token.isEmpty()) return "(empty)";
        return token.length() <= 8 ? token : token.substring(0, 8);
    }
}
