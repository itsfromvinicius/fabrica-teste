from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

FORTALEZA = ZoneInfo("America/Fortaleza")


def semana_do_video(publicado_em):
    dia = datetime.fromisoformat(publicado_em).astimezone(FORTALEZA).date()
    return (dia - timedelta(days=dia.weekday())).isoformat()
