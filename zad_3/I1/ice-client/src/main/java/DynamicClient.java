import com.zeroc.Ice.Communicator;
import com.zeroc.Ice.InputStream;
import com.zeroc.Ice.Object.Ice_invokeResult;
import com.zeroc.Ice.ObjectPrx;
import com.zeroc.Ice.OperationMode;
import com.zeroc.Ice.OutputStream;
import com.zeroc.Ice.Util;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public class DynamicClient {

    private static final String PROXY_STRING =
            "catalog:default -h localhost -p 10000";

    /** Local Object — NOT a Slice-generated class. Used only for readability. */
    static final class Book {
        final String isbn, title, author;
        final int year;
        Book(String isbn, String title, String author, int year) {
            this.isbn = isbn; 
            this.title = title;
            this.author = author; 
            this.year = year;
        }
        @Override public String toString() {
            return String.format("%s — %s (%s, %d)", isbn, title, author, year);
        }
    }

    public static void main(String[] args) {
        String author = args.length >= 1 ? args[0] : "K&R";
        String isbn   = args.length >= 2 ? args[1] : "978-0-13-110362-7";
        String missingIsbn = "000-0-00-000000-0";

        try (Communicator communicator = Util.initialize(args)) {
            ObjectPrx proxy = communicator.stringToProxy(PROXY_STRING);


            System.out.println("=== Dynamic Ice Client ===");
            System.out.println("Proxy: " + PROXY_STRING);
            System.out.println();

            callListAuthors(communicator, proxy);
            System.out.println();

            callAddBook(communicator, proxy,
                    new Book(
                        "978-1-49-190399-2",
                        "Designing Data-Intensive Applications",
                        "Kleppmann",
                        2017));
            System.out.println();

            callFindByAuthor(communicator, proxy, author);
            System.out.println();

            callGetBook(communicator, proxy, isbn);
            System.out.println();

            callGetBook(communicator, proxy, missingIsbn);
        }
    }

    private static void callAddBook(Communicator comm, ObjectPrx proxy, Book b) {
        System.out.println("--- addBook(" + b + ") ---");

        byte[] inParams = encap(comm, out -> {
            out.writeString(b.isbn);
            out.writeString(b.title);
            out.writeString(b.author);
            out.writeInt(b.year);
        });

        Ice_invokeResult r = proxy.ice_invoke("addBook", OperationMode.Idempotent, inParams);

        if (!r.returnValue) {
            System.out.println("Unexpected user exception");
            return;
        }

        InputStream in = new InputStream(comm, r.outParams);
        in.startEncapsulation();
        int count = in.readInt();
        in.endEncapsulation();

        System.out.println("Catalog size is now: " + count);
    }

    private static void callFindByAuthor(Communicator comm, ObjectPrx proxy, String author) {
        System.out.println("--- findByAuthor(\"" + author + "\") ---");

        byte[] inParams = encap(comm, out -> out.writeString(author));

        Ice_invokeResult r = proxy.ice_invoke("findByAuthor", OperationMode.Idempotent, inParams);

        if (!r.returnValue) {
            System.out.println("Unexpected user exception");
            return;
        }

        InputStream in = new InputStream(comm, r.outParams);
        in.startEncapsulation();
        int n = in.readAndCheckSeqSize(4);
        List<Book> result = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            String i_isbn   = in.readString();
            String i_title  = in.readString();
            String i_author = in.readString();
            int    i_year   = in.readInt();
            result.add(new Book(i_isbn, i_title, i_author, i_year));
        }
        in.endEncapsulation();

        if (result.isEmpty()) {
            System.out.println("No books found for author " + author);
        } else {
            System.out.println("Found " + result.size() + " book(s):");
            for (Book b : result) System.out.println("  " + b);
        }
    }

    private static void callGetBook(Communicator comm, ObjectPrx proxy, String isbn) {
        System.out.println("--- getBook(\"" + isbn + "\") ---");

        byte[] inParams = encap(comm, out -> out.writeString(isbn));

        Ice_invokeResult r = proxy.ice_invoke("getBook", OperationMode.Idempotent, inParams);

        if (!r.returnValue) {
            System.out.println("not found (server raised a user exception)");
            return;
        }

        InputStream in = new InputStream(comm, r.outParams);
        in.startEncapsulation();
        Book b = new Book(
                in.readString(),
                in.readString(),
                in.readString(),
                in.readInt());
        in.endEncapsulation();
        System.out.println("Found: " + b);
    }

    private static void callListAuthors(Communicator comm, ObjectPrx proxy) {
        System.out.println("--- listAuthors() ---");

        Ice_invokeResult r = proxy.ice_invoke("listAuthors", OperationMode.Idempotent, new byte[0]);

        if (!r.returnValue) {
            System.out.println("Unexpected user exception");
            return;
        }

        InputStream in = new InputStream(comm, r.outParams);
        in.startEncapsulation();
        String[] authors = in.readStringSeq();
        in.endEncapsulation();

        System.out.println("Authors: " + String.join(", ", authors));
    }

    private static byte[] encap(Communicator comm, Consumer<OutputStream> writer) {
        OutputStream out = new OutputStream(comm);
        out.startEncapsulation();
        writer.accept(out);
        out.endEncapsulation();
        return out.finished();
    }
}