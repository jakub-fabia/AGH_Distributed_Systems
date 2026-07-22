module Library {
    struct Book {
        string isbn;
        string title;
        string author;
        int year;
    }

    sequence<Book> BookSeq;
    sequence<string> StringSeq;

    exception NotFoundException {
        string reason;
    }

    interface Catalog {
        idempotent int addBook(Book b);
        idempotent BookSeq findByAuthor(string author);
        idempotent Book getBook(string isbn) throws NotFoundException;
        idempotent StringSeq listAuthors();
    }
}