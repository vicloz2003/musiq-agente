import { useEffect, useRef, useState } from 'react'

import { preguntarAlAsistente } from '../api/cliente.js'

const EJEMPLOS = [
  'Créame una playlist de 8 canciones sobre desamor',
  'Una playlist que empiece triste y termine con ganas de fiesta',
  'Canciones para motivarme en el gimnasio',
  'Hazme una playlist',
]

const NOMBRE_DE_RUTA = {
  playlist: { texto: 'Playlist', clase: 'pill-ok' },
  aclarar: { texto: 'Necesito un dato', clase: 'pill-aviso' },
  fuera_de_alcance: { texto: 'Fuera de alcance', clase: 'pill-neutra' },
  error: { texto: 'Servicio no disponible', clase: 'pill-aviso' },
}

function Playlist({ respuesta }) {
  return respuesta.secciones.map((seccion) => {
    const canciones = respuesta.canciones.filter((c) => c.seccion === seccion)
    if (!canciones.length) return null
    return (
      <div key={seccion} className="pila-chica">
        {respuesta.secciones.length > 1 && <h3 className="subtitulo-chico">{seccion}</h3>}
        <ol className="playlist">
          {canciones.map((c) => (
            <li key={`${c.titulo} ${c.artista}`}>
              <div className="playlist-cancion">
                <div>
                  <b>{c.titulo}</b> · <span className="suave">{c.artista}</span>
                  <div className="playlist-palabras">
                    {c.palabras_en_comun.map((p) => (
                      <span key={p} className="pill pill-neutra">
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
                <a href={c.enlace} target="_blank" rel="noreferrer" className="enlace">
                  Escuchar ↗
                </a>
              </div>
            </li>
          ))}
        </ol>
      </div>
    )
  })
}

function TurnoAgente({ respuesta }) {
  const ruta = NOMBRE_DE_RUTA[respuesta.ruta]
  return (
    <section className="tarjeta pila" aria-label="Respuesta del asistente">
      <div className="hilera-separada">
        {respuesta.titulo ? (
          <h2 className="subtitulo">{respuesta.titulo}</h2>
        ) : (
          <span className="ceja">Asistente</span>
        )}
        <span className={`pill ${ruta.clase}`}>{ruta.texto}</span>
      </div>
      <p className="parrafo">{respuesta.mensaje}</p>
      {respuesta.canciones.length > 0 && <Playlist respuesta={respuesta} />}
      <details className="pasos">
        <summary>Cómo lo decidió</summary>
        <ol>
          {respuesta.pasos.map((paso, i) => (
            <li key={i}>
              <b>{paso.evento}</b> — {paso.detalle}
            </li>
          ))}
        </ol>
        <p className="nota">
          {respuesta.llamadas_llm} llamadas al LLM · {respuesta.consultas_modelo} consultas al
          modelo de Musiq · {respuesta.segundos} s · turno {respuesta.turno}
        </p>
      </details>
    </section>
  )
}

export default function Asistente() {
  const [mensaje, setMensaje] = useState('')
  const [turnos, setTurnos] = useState([])
  const [pensando, setPensando] = useState(false)
  const [error, setError] = useState('')
  const final = useRef(null)

  useEffect(() => {
    final.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [turnos, pensando])

  // Si el asistente pidió un dato, el pedido anterior viaja con la respuesta del usuario.
  function pedidoAnterior() {
    const ultimo = turnos.at(-1)
    if (ultimo?.rol !== 'agente' || ultimo.respuesta.ruta !== 'aclarar') return null
    return turnos.at(-2)?.pedido ?? null
  }

  async function enviar(texto) {
    const limpio = texto.trim()
    if (!limpio || pensando) return
    const anterior = pedidoAnterior()
    const pedido = anterior ? `${anterior}. ${limpio}` : limpio
    setTurnos((t) => [...t, { rol: 'usuario', texto: limpio, pedido }])
    setMensaje('')
    setError('')
    setPensando(true)
    try {
      const respuesta = await preguntarAlAsistente(limpio, anterior)
      setTurnos((t) => [...t, { rol: 'agente', respuesta }])
    } catch (e) {
      setError(e.message)
    } finally {
      setPensando(false)
    }
  }

  function alPresionarTecla(evento) {
    if (evento.key === 'Enter' && !evento.shiftKey) {
      evento.preventDefault()
      enviar(mensaje)
    }
  }

  return (
    <div className="columna-media pila-grande">
      <header className="pila-chica">
        <span className="ceja">Asistente con IA</span>
        <h1 className="titulo titulo-portada">Tu playlist por letra</h1>
        <p className="entrada">
          Dime un tema, una emoción o una historia y armo una playlist con las canciones del
          catálogo cuya letra habla de eso.
        </p>
      </header>

      {turnos.length === 0 && (
        <div className="filtros" aria-label="Ejemplos">
          {EJEMPLOS.map((ejemplo) => (
            <button key={ejemplo} type="button" className="chip" onClick={() => enviar(ejemplo)}>
              {ejemplo}
            </button>
          ))}
        </div>
      )}

      {turnos.map((turno, i) =>
        turno.rol === 'usuario' ? (
          <div key={i} className="chat-usuario">
            {turno.texto}
          </div>
        ) : (
          <TurnoAgente key={i} respuesta={turno.respuesta} />
        ),
      )}

      {pensando && (
        <p role="status" className="nota">
          Pensando… planifico, busco con el modelo y verifico cada canción (puede tardar hasta
          un minuto).
        </p>
      )}

      <form
        className="tarjeta pila"
        onSubmit={(evento) => {
          evento.preventDefault()
          enviar(mensaje)
        }}
      >
        <label htmlFor="mensaje" className="etiqueta">
          {pedidoAnterior() ? 'Responde al asistente' : '¿Qué playlist quieres?'}
        </label>
        <textarea
          id="mensaje"
          className="campo"
          rows="2"
          maxLength={300}
          placeholder="Por ejemplo: canciones para olvidar a alguien"
          value={mensaje}
          onChange={(evento) => setMensaje(evento.target.value)}
          onKeyDown={alPresionarTecla}
        />
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <div>
          <button type="submit" className="boton-principal" disabled={pensando || !mensaje.trim()}>
            {pensando ? 'Armando…' : 'Enviar'}
          </button>
        </div>
      </form>
      <span ref={final} />
    </div>
  )
}
