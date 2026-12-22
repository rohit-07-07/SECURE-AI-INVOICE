from wsgiref.simple_server import make_server
from core.wsgi import application

make_server("127.0.0.1", 8000, application).serve_forever()
