from wsgiref.simple_server import make_server, ServerHandler

ServerHandler.server_software = None
from core.wsgi import application

make_server("127.0.0.1", 8000, application).serve_forever()
