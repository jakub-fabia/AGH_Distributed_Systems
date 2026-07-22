import org.apache.zookeeper.CreateMode;
import org.apache.zookeeper.KeeperException;
import org.apache.zookeeper.WatchedEvent;
import org.apache.zookeeper.Watcher;
import org.apache.zookeeper.ZooDefs;
import org.apache.zookeeper.ZooKeeper;
import org.apache.zookeeper.data.Stat;

import javax.swing.*;
import java.awt.*;
import java.io.IOException;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class ZnodeWatcherApp implements Watcher {

    private static final String NODE = "/a";

    private final String connectString;
    private final String[] guiCommand;

    private ZooKeeper zk;
    private final CountDownLatch connectedSignal = new CountDownLatch(1);

    private volatile Process guiProcess;

    private volatile boolean closing = false;

    private final TreeFrame ui;

    public ZnodeWatcherApp(String connectString, String[] guiCommand) {
        this.connectString = connectString;
        this.guiCommand = guiCommand;
        this.ui = new TreeFrame(this);
    }

    public void start() throws IOException, InterruptedException {
        ui.show();
        ui.log("Laczenie z ensemble: " + connectString);
        zk = new ZooKeeper(connectString, 5000, this);
        connectedSignal.await(10, TimeUnit.SECONDS);
        ui.setConnected(true);
        ui.log("Polaczono z ZooKeeper.");
        try {
            arm();
            ensureNodeExists();
            refreshView();
        } catch (KeeperException e) {
            ui.log("Blad inicjalizacji: " + e.getMessage());
        }
    }

    private void ensureNodeExists() throws KeeperException, InterruptedException {
        if (zk.exists(NODE, this) == null) {
            ui.log("Znode \"" + NODE + "\" nie istnieje - tworze.");
            zk.create(NODE, new byte[0], ZooDefs.Ids.OPEN_ACL_UNSAFE, CreateMode.PERSISTENT);
        } else {
            ui.log("Znode \"" + NODE + "\" juz istnieje.");
            startGuiApp();
        }
    }

    private synchronized int arm() throws KeeperException, InterruptedException {
        Stat st = zk.exists(NODE, this);
        if (st == null) {
            return -1;
        }
        return countDescendants(NODE);
    }

    private int countDescendants(String path) throws KeeperException, InterruptedException {
        List<String> children = zk.getChildren(path, this);
        int total = children.size();
        for (String child : children) {
            String childPath = path.equals("/") ? "/" + child : path + "/" + child;
            total += countDescendants(childPath);
        }
        return total;
    }

    @Override
    public void process(WatchedEvent event) {
        Event.EventType type = event.getType();

        if (type == Event.EventType.None) {
            switch (event.getState()) {
                case SyncConnected:
                    connectedSignal.countDown();
                    ui.setConnected(true);
                    break;
                case Disconnected:
                    ui.setConnected(false);
                    ui.log("Rozlaczono (chwilowo) - probuje innego serwera ensemble...");
                    break;
                case Expired:
                    ui.setConnected(false);
                    ui.log("Sesja wygasla.");
                    break;
                default:
                    break;
            }
            return;
        }

        String path = event.getPath();
        if (path == null || !(path.equals(NODE) || path.startsWith(NODE + "/"))) {
            return;
        }

        try {
            switch (type) {
                case NodeCreated:
                    if (path.equals(NODE)) {
                        ui.log("Utworzono znode \"" + NODE + "\".");
                        startGuiApp();
                    }
                    break;
                case NodeDeleted:
                    if (path.equals(NODE)) {
                        ui.log("Skasowano znode \"" + NODE + "\" - zamykam aplikacje.");
                        shutdown();
                        return;
                    }
                    break;
                case NodeChildrenChanged:
                    break;
                default:
                    break;
            }
            arm();
            refreshView();
        } catch (KeeperException | InterruptedException e) {
            ui.log("Blad obslugi zdarzenia: " + e.getMessage());
        }
    }

    private synchronized void startGuiApp() {
        if (guiProcess != null && guiProcess.isAlive()) {
            return;
        }
        try {
            ProcessBuilder pb = new ProcessBuilder(guiCommand);
            pb.inheritIO();
            guiProcess = pb.start();
        } catch (IOException e) {
            ui.log("Nie udalo sie uruchomic aplikacji zewnetrznej: " + e.getMessage());
        }
    }

    private synchronized void stopGuiApp() {
        if (guiProcess == null) {
            return;
        }
        if (guiProcess.isAlive()) {
            guiProcess.destroy();
            try {
                if (!guiProcess.waitFor(3, TimeUnit.SECONDS)) {
                    guiProcess.destroyForcibly();
                }
            } catch (InterruptedException e) {
                guiProcess.destroyForcibly();
                Thread.currentThread().interrupt();
            }
            ui.log("Zatrzymano aplikacje zewnetrzna.");
        }
        guiProcess = null;
    }

    void refreshView() {
        ui.setTree(buildTree());
    }

    String buildTree() {
        StringBuilder sb = new StringBuilder();
        try {
            if (zk.exists(NODE, false) == null) {
                return "(znode \"" + NODE + "\" nie istnieje)";
            }
            buildTree(NODE, "", sb);
        } catch (KeeperException | InterruptedException e) {
            return "Blad odczytu drzewa: " + e.getMessage();
        }
        return sb.toString();
    }

    private int buildTree(String path, String indent, StringBuilder sb)
            throws KeeperException, InterruptedException {
        String name = path.equals(NODE) ? NODE : path.substring(path.lastIndexOf('/') + 1);
        byte[] data = zk.getData(path, false, null);
        String dataStr = (data != null && data.length > 0)
                ? " = \"" + new String(data) + "\"" : "";

        List<String> children = zk.getChildren(path, false);
        Collections.sort(children);
        StringBuilder childSb = new StringBuilder();
        int descendants = children.size();
        for (String child : children) {
            String childPath = path.equals("/") ? "/" + child : path + "/" + child;
            descendants += buildTree(childPath, indent + "    ", childSb);
        }

        sb.append(indent).append(name).append(dataStr)
                .append("  [potomkow: ").append(descendants).append("]\n");
        sb.append(childSb);
        return descendants;
    }

    void shutdown() {
        if (closing) {
            return;
        }
        closing = true;
        stopGuiApp();
        System.exit(0);
    }

    void close() {
        stopGuiApp();
        if (zk != null) {
            try {
                zk.close();
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("Uzycie: java ZnodeWatcherApp <connectString> <komenda GUI ...>");
            System.err.println("Np.:   java ZnodeWatcherApp localhost:2181,localhost:2182,localhost:2183 xclock");
            System.exit(1);
        }
        String connectString = args[0];
        String[] guiCommand = new String[args.length - 1];
        System.arraycopy(args, 1, guiCommand, 0, guiCommand.length);

        ZnodeWatcherApp app = new ZnodeWatcherApp(connectString, guiCommand);
        Runtime.getRuntime().addShutdownHook(new Thread(app::close));
        app.start();
    }

    static final class TreeFrame {
        private final ZnodeWatcherApp owner;
        private JFrame frame;
        private JLabel statusLabel;
        private JTextArea treeArea;

        TreeFrame(ZnodeWatcherApp owner) {
            this.owner = owner;
        }

        void show() {
            try {
                SwingUtilities.invokeAndWait(this::build);
            } catch (Exception e) {
                throw new RuntimeException(e);
            }
        }

        private void build() {
            frame = new JFrame("SR zad.6 - drzewo /a (ZooKeeper)");
            frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
            frame.setLayout(new BorderLayout(8, 8));

            statusLabel = new JLabel();
            statusLabel.setBorder(BorderFactory.createEmptyBorder(8, 10, 4, 10));
            frame.add(statusLabel, BorderLayout.NORTH);

            treeArea = new JTextArea(20, 50);
            treeArea.setEditable(false);
            treeArea.setFont(new Font(Font.MONOSPACED, Font.PLAIN, 14));
            frame.add(new JScrollPane(treeArea), BorderLayout.CENTER);

            JButton refresh = new JButton("Odswiez");
            refresh.addActionListener(e -> owner.refreshView());
            JPanel south = new JPanel(new FlowLayout(FlowLayout.CENTER));
            south.add(refresh);
            frame.add(south, BorderLayout.SOUTH);

            setConnected(false);
            setTree("(laczenie...)");

            frame.setSize(560, 460);
            frame.setLocationByPlatform(true);
            frame.setVisible(true);
        }

        void setConnected(boolean connected) {
            run(() -> statusLabel.setText("ZooKeeper: "
                    + (connected ? "POLACZONO" : "brak polaczenia")
                    + "   |   znode \"/a\" (drzewo na zywo)"));
        }

        void setTree(String tree) {
            run(() -> treeArea.setText(tree));
        }

        void log(String message) {
            System.out.println(message);
        }

        private void run(Runnable r) {
            if (SwingUtilities.isEventDispatchThread()) {
                r.run();
            } else {
                SwingUtilities.invokeLater(r);
            }
        }
    }
}
