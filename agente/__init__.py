"""Asistente de playlists de Musiq.

Un agente que arma playlists por tema con las canciones del catálogo, usando el modelo de
identificación de Musiq como herramienta. Aplica dos patrones agénticos:

- Router y especialistas (enrutador.py): decide si el pedido se atiende, se aclara o se rechaza.
- Plan-and-Execute (planificador.py, ejecutor.py, verificador.py): planifica secciones,
  las ejecuta con la herramienta, verifica y replanifica lo que quedó incompleto.
"""
