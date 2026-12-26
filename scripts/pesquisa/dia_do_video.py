from datetime import datetime


def dia_do_video(publicado_em):
    return datetime.fromisoformat(publicado_em).date().isoformat()
