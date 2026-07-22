package notifications.server;

import io.grpc.Server;
import io.grpc.netty.shaded.io.grpc.netty.NettyServerBuilder;
import io.grpc.protobuf.services.ProtoReflectionServiceV1;
import notifications.server.generator.EventGenerator;
import notifications.server.grpc.EventServiceImpl;
import notifications.server.registry.SubscriberRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.time.Duration;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public final class Main {
    private static final Logger log = LoggerFactory.getLogger(Main.class);

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(System.getProperty("grpc.port", "50051"));

        SubscriberRegistry registry = new SubscriberRegistry(Duration.ofMinutes(5));
        EventGenerator generator = new EventGenerator(registry);

        Server server = NettyServerBuilder.forPort(port)
                .addService(new EventServiceImpl(registry))
                .addService(ProtoReflectionServiceV1.newInstance())
                .keepAliveTime(30, TimeUnit.SECONDS)
                .keepAliveTimeout(10, TimeUnit.SECONDS)
                .permitKeepAliveTime(20, TimeUnit.SECONDS)
                .permitKeepAliveWithoutCalls(true)
                .maxConcurrentCallsPerConnection(100)
                .build()
                .start();

        log.info("gRPC server listening on port {}", port);

        generator.start();
        ScheduledExecutorService reaper = Executors.newSingleThreadScheduledExecutor(r -> {
            Thread t = new Thread(r, "ttl-reaper");
            t.setDaemon(true);
            return t;
        });
        reaper.scheduleAtFixedRate(registry::reapExpired, 1, 1, TimeUnit.MINUTES);
        log.info("ttl-reaper scheduled (every 1min, threshold=5min)");

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            log.info("shutting down gRPC server...");
            generator.shutdown();
            reaper.shutdownNow();
            server.shutdown();
            try {
                if (!server.awaitTermination(10, TimeUnit.SECONDS)) {
                    server.shutdownNow();
                }
            } catch (InterruptedException ie) {
                Thread.currentThread().interrupt();
                server.shutdownNow();
            }
        }, "grpc-shutdown"));

        server.awaitTermination();
    }

    private Main() {}
}
