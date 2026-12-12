from user_backend import models
import user_backend.models.base
from user_backend.db.session import engine

def initdb():
    user_backend.models.base.Base.metadata.create_all(engine)