import sys

from canivro.__main__ import main
from canivro.import_csv import main as import_csv

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "import-opening":
        del sys.argv[1]
        import_csv()
    else:
        main()
