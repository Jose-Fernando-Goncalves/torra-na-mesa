import os
import tempfile

os.environ["TORRA_BANCO"] = os.path.join(tempfile.mkdtemp(), "teste.db")
