import os
import sys
import Ice

SLICE_FILE = os.path.join('/workspace/library.ice')
Ice.loadSlice(f"-I{os.path.dirname(SLICE_FILE)} {SLICE_FILE}")

import Library


class CatalogI(Library.Catalog):
    def __init__(self):
        self._books = {}
        for b in [
            Library.Book("978-0-13-110362-7",
                         "The C Programming Language", "K&R", 1978),
            Library.Book("978-0-20-163361-0",
                         "Design Patterns", "GoF", 1994),
            Library.Book("978-0-13-468599-1",
                         "The Go Programming Language", "K&R", 2015),
            Library.Book("978-0-20-161622-4",
                         "The Pragmatic Programmer", "Hunt & Thomas", 1999),
        ]:
            self._books[b.isbn] = b

    def addBook(self, book, current=None):
        self._books[book.isbn] = book
        print(f"[server] addBook({book.isbn}) -> catalog size {len(self._books)}")
        return len(self._books)

    def findByAuthor(self, author, current=None):
        result = [b for b in self._books.values() if b.author == author]
        print(f"[server] findByAuthor({author!r}) -> {len(result)} book(s)")
        return result

    def getBook(self, isbn, current=None):
        if isbn not in self._books:
            print(f"[server] getBook({isbn!r}) -> NotFoundException")
            raise Library.NotFoundException(reason=f"ISBN {isbn} not found")
        print(f"[server] getBook({isbn!r}) -> ok")
        return self._books[isbn]

    def listAuthors(self, current=None):
        authors = sorted({b.author for b in self._books.values()})
        print(f"[server] listAuthors() -> {authors}")
        return authors


def main():
    with Ice.initialize(sys.argv) as communicator:
        adapter = communicator.createObjectAdapterWithEndpoints(
            "CatalogAdapter", "default -h 0.0.0.0 -p 10000")
        adapter.add(CatalogI(), Ice.stringToIdentity("catalog"))
        adapter.activate()
        print("Server ready on 'catalog:default -h localhost -p 10000'")
        print("Press Ctrl-C to stop.")
        try:
            communicator.waitForShutdown()
        except KeyboardInterrupt:
            print("\nShutting down.")


if __name__ == "__main__":
    main()