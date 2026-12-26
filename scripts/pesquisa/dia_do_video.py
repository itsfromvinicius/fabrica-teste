from datetime import datetime

from scripts.pesquisa.semana_do_video import FORTALEZA


def dia_do_video(publicado_em):
    return datetime.fromisoformat(publicado_em).astimezone(FORTALEZA).date().isoformat()
