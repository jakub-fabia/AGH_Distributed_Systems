package notifications.server.grpc;

import io.grpc.Status;
import io.grpc.stub.ServerCallStreamObserver;
import io.grpc.stub.StreamObserver;
import notifications.server.generator.EventGenerator;
import notifications.server.registry.Subscriber;
import notifications.server.registry.SubscriberRegistry;
import notifications.v1.CatalogRequest;
import notifications.v1.CatalogResponse;
import notifications.v1.EventCategory;
import notifications.v1.EventNotification;
import notifications.v1.EventServiceGrpc;
import notifications.v1.SubscribeRequest;
import notifications.v1.UnsubscribeRequest;
import notifications.v1.UnsubscribeResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.List;
import java.util.concurrent.TimeUnit;

public final class EventServiceImpl extends EventServiceGrpc.EventServiceImplBase {
    private static final Logger log = LoggerFactory.getLogger(EventServiceImpl.class);

    private final SubscriberRegistry registry;

    public EventServiceImpl(SubscriberRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void subscribe(SubscribeRequest request, StreamObserver<EventNotification> responseObserver) {
        String token = request.getSubscriptionToken();
        if (token.isBlank()) {
            responseObserver.onError(Status.INVALID_ARGUMENT
                    .withDescription("subscription_token is required")
                    .asRuntimeException());
            return;
        }
        if (request.getCategoriesCount() == 0) {
            responseObserver.onError(Status.INVALID_ARGUMENT
                    .withDescription("at least one category is required")
                    .asRuntimeException());
            return;
        }
        if (request.getCitiesCount() == 0) {
            responseObserver.onError(Status.INVALID_ARGUMENT
                    .withDescription("at least one city is required")
                    .asRuntimeException());
            return;
        }

        final String tokenPrefix = SubscriberRegistry.tokenPrefix(token);
        final ServerCallStreamObserver<EventNotification> observer =
                (ServerCallStreamObserver<EventNotification>) responseObserver;

        Subscriber sub = registry.getOrCreate(token);
        long resumeFromSeq = request.getResumeFromSeq();
        List<EventNotification> replay;

        synchronized (sub) {
            sub.updateFilter(request);
            sub.touch();
            sub.drainLiveQueue();
            replay = sub.replaySnapshot(resumeFromSeq);
        }
        log.info("subscribe: token={} resume_from_seq={} replay={} bufferSize={} registrySize={}",
                tokenPrefix, resumeFromSeq, replay.size(), sub.bufferSize(), registry.size());

        final Pumper pumper = new Pumper(sub, observer, replay, tokenPrefix);
        final Runnable cancelHandle = pumper::stop;

        observer.setOnCancelHandler(() -> {
            log.info("subscribe: onCancel token={} bufferSize={}", tokenPrefix, sub.bufferSize());
            sub.touch();
            pumper.stop();
            sub.clearCancelHandle(cancelHandle);
        });

        Runnable prev = sub.swapCancelHandle(cancelHandle);
        if (prev != null) {
            prev.run();
        }

        pumper.start();
    }

    @Override
    public void unsubscribe(UnsubscribeRequest request, StreamObserver<UnsubscribeResponse> responseObserver) {
        String token = request.getSubscriptionToken();
        Subscriber removed = registry.remove(token);
        int bufferSize = removed == null ? 0 : removed.bufferSize();
        if (removed != null) {
            Runnable cancel = removed.swapCancelHandle(null);
            if (cancel != null) cancel.run();
        }
        log.info("unsubscribe: token={} ok={} dropped_buffered={}",
                SubscriberRegistry.tokenPrefix(token), removed != null, bufferSize);
        responseObserver.onNext(UnsubscribeResponse.newBuilder()
                .setOk(removed != null)
                .setDroppedBuffered(bufferSize)
                .build());
        responseObserver.onCompleted();
    }

    @Override
    public void listCatalog(CatalogRequest request, StreamObserver<CatalogResponse> responseObserver) {
        CatalogResponse resp = CatalogResponse.newBuilder()
                .addSupportedCategories(EventCategory.EVENT_CATEGORY_SPORTS)
                .addSupportedCategories(EventCategory.EVENT_CATEGORY_CULTURE)
                .addSupportedCategories(EventCategory.EVENT_CATEGORY_TECH)
                .addSupportedCategories(EventCategory.EVENT_CATEGORY_COMMUNITY)
                .addAllKnownTags(EventGenerator.KNOWN_TAGS)
                .addAllKnownCities(EventGenerator.KNOWN_CITIES)
                .build();
        responseObserver.onNext(resp);
        responseObserver.onCompleted();
    }

    private static final class Pumper implements Runnable {
        private static final Logger log = LoggerFactory.getLogger(Pumper.class);
        private final Subscriber subscriber;
        private final ServerCallStreamObserver<EventNotification> observer;
        private final List<EventNotification> initialReplay;
        private final String tokenPrefix;
        private volatile boolean stopped = false;
        private Thread thread;

        Pumper(Subscriber subscriber,
               ServerCallStreamObserver<EventNotification> observer,
               List<EventNotification> initialReplay,
               String tokenPrefix) {
            this.subscriber = subscriber;
            this.observer = observer;
            this.initialReplay = initialReplay;
            this.tokenPrefix = tokenPrefix;
        }

        void start() {
            thread = new Thread(this, "pump-" + tokenPrefix);
            thread.setDaemon(true);
            thread.start();
        }

        void stop() {
            stopped = true;
            Thread t = thread;
            if (t != null) t.interrupt();
        }

        @Override
        public void run() {
            try {
                for (EventNotification e : initialReplay) {
                    if (stopped || observer.isCancelled()) return;
                    observer.onNext(e);
                    subscriber.touch();
                    log.debug("pumper: replay seq={} -> token={}", e.getSeq(), tokenPrefix);
                }
                while (!stopped && !observer.isCancelled()) {
                    EventNotification e = subscriber.liveQueue().poll(500, TimeUnit.MILLISECONDS);
                    if (e == null) continue;
                    observer.onNext(e);
                    subscriber.touch();
                    log.debug("pumper: live seq={} -> token={} bufferSize={}",
                            e.getSeq(), tokenPrefix, subscriber.bufferSize());
                }
            } catch (InterruptedException ignored) {
            } catch (Throwable t) {
                log.debug("pumper: exiting for token={} cause={}", tokenPrefix, t.toString());
            }
        }
    }
}
