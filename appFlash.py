import streamlit as st
import json
from google import genai
from streamlit_mic_recorder import mic_recorder
# Rimuoviamo 'import config' perché sul web non ci sarà

# Inizializzazione Gemini usando i Secrets di Streamlit
# Questa riga pescherà la chiave direttamente dalle impostazioni del sito
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

def cattura_foto_mercato():
    immagini = []
    for idx in [0, 1]: # Le tue due camere testate
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
        if cap.isOpened():
            time.sleep(0.5)
            ret, frame = cap.read()
            if ret:
                _, buffer = cv2.imencode('.jpg', frame)
                immagini.append(buffer.tobytes())
            cap.release()
    return immagini

def analizza_multimodale(audio_bytes, foto_list, cliente):
    prompt = f"""
    Analizza per il cliente: {cliente}.
    Sii estremamente preciso nella classificazione ortofrutticola.
    
    REGOLE JSON:
    - prodotto: il nome generale (es. Mele, Pomodoro, Pesche)
    - varieta: il tipo specifico (es. Golden Delicious, Datterino, Percoca)
    - marca: il produttore (es. Cillia, Meridionale)
    - peso_kg: numero decimale (es. 144.4)
    
    Restituisci questo JSON:
    {{
      "cliente": "{cliente}",
      "dati_audio": {{
        "prodotto": "str",
        "varieta": "str",
        "quantita": int,
        "marca": "str",
        "peso_kg": float
      }},
      "dati_visione": {{
        "casse_contate": int,
        "marca_visto": "str",
        "conferma_prodotto": "str"
      }},
      "frase_trascritta": "stringa completa della pesata"
    }}
    """
    
    contenuti = [prompt, genai.types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")]
    for f in foto_list:
        contenuti.append(genai.types.Part.from_bytes(data=f, mime_type="image/jpeg"))

    response = client.models.generate_content(model="gemini-2.0-flash", contents=contenuti)
    return json.loads(response.text.strip().replace('```json', '').replace('```', ''))

# --- INTERFACCIA ---
st.set_page_config(layout="wide", page_title="Mercato Pro")

if 'cliente' not in st.session_state: st.session_state.cliente = None
if 'storico' not in st.session_state: st.session_state.storico = []

# Sidebar per Cliente
with st.sidebar:
    st.header("👤 Cliente Attivo")
    if st.session_state.cliente:
        st.success(f"**{st.session_state.cliente.upper()}**")
        if st.button("Chiudi Sessione"):
            st.session_state.cliente = None
            st.rerun()

st.title("🍏 Sistema Pesatura Intelligente")

if not st.session_state.cliente:
    st.info("🎤 Dì 'Scrivi segna [Nome]' per iniziare")
    audio_init = mic_recorder(start_prompt="Attiva Cliente", stop_prompt="Stop", key='init')
    if audio_init:
        res = client.models.generate_content(model="gemini-2.0-flash", contents=["Estrai solo il nome:", genai.types.Part.from_bytes(data=audio_init['bytes'], mime_type="audio/wav")])
        st.session_state.cliente = res.text.strip()
        st.rerun()
else:
    # PARTE 2: REGISTRAZIONE
    audio_p = mic_recorder(start_prompt="🎤 REGISTRA PESATA", stop_prompt="🛑 STOP E ANALIZZA", key='pesata')

    if audio_p:
        with st.spinner("Elaborazione in corso..."):
            foto = cattura_foto_mercato()
            risultato = analizza_multimodale(audio_p['bytes'], foto, st.session_state.cliente)
            
            # Salviamo tutto nello storico
            st.session_state.storico.append({
                "frase": risultato.get("frase_trascritta", "Pesata senza testo"),
                "audio": audio_p['bytes'],
                "foto": foto,
                "json": risultato
            })

# --- PARTE 3: TABELLA STORICO ---
st.subheader("📋 Registro Operazioni")

for item in reversed(st.session_state.storico):
    # Vediamo solo la frase nella riga della tabella
    with st.expander(f"💬 {item['frase']}"):
        col_info, col_media = st.columns([1, 1])
        
        with col_info:
            st.write("### 📊 Dati Estratti")
            st.json(item['json'])
            st.write("### 🔊 Audio Registrato")
            st.audio(item['audio'], format="audio/wav")
            
        with col_media:
            st.write("### 📸 Foto Camere (Laterale e Sopra)")
            c_img1, c_img2 = st.columns(2)
            if len(item['foto']) > 0: c_img1.image(item['foto'][0], use_container_width=True, caption="Camera 0")
            if len(item['foto']) > 1: c_img2.image(item['foto'][1], use_container_width=True, caption="Camera 1")