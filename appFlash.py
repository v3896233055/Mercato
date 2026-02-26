import streamlit as st
import json
from google import genai
from streamlit_mic_recorder import mic_recorder

# Inizializzazione Gemini usando i Secrets del sito
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

st.set_page_config(page_title="Pesatore Mercato", layout="wide")

# Stato dell'app
if 'cliente' not in st.session_state: st.session_state.cliente = None
if 'storico' not in st.session_state: st.session_state.storico = []

# --- 1. CLIENTE ATTIVO ---
with st.sidebar:
    if st.session_state.cliente:
        st.success(f"Cliente: {st.session_state.cliente}")
        if st.button("Esci"): st.session_state.cliente = None; st.rerun()

st.title("🍏 Pesatura via Web")

if not st.session_state.cliente:
    st.info("🎤 Dì 'Segna [Nome]' per iniziare")
    audio_init = mic_recorder(start_prompt="🎤 Attiva Cliente", stop_prompt="🛑 Stop", key='init')
    if audio_init:
        res = client.models.generate_content(model="gemini-2.0-flash", contents=["Estrai solo il nome:", genai.types.Part.from_bytes(data=audio_init['bytes'], mime_type="audio/wav")])
        st.session_state.cliente = res.text.strip()
        st.rerun()

# --- 2. FOTO E AUDIO (SISTEMA WEB) ---
else:
    st.subheader(f"Sessione: {st.session_state.cliente}")
    
    # Sul telefono appariranno due tasti per scattare le foto
    col1, col2 = st.columns(2)
    with col1:
        f1 = st.camera_input("Foto 1: Etichetta/Marca", key="c1")
    with col2:
        f2 = st.camera_input("Foto 2: Prodotto/Casse", key="c2")

    audio_p = mic_recorder(start_prompt="🎤 Registra Pesata e Analizza", stop_prompt="🛑 ELABORA", key='pesata')

    if audio_p and f1 and f2:
        with st.spinner("Gemini sta analizzando..."):
            prompt = f"""
            Analizza per cliente {st.session_state.cliente}. 
            Dividi Prodotto (es. Mele) da Varietà (es. Golden).
            Conta le casse e trova la marca.
            JSON:
            {{
              "cliente": "{st.session_state.cliente}",
              "prodotto": "str", "varieta": "str", "marca": "str", "peso": float, "casse": int,
              "frase": "str"
            }}
            """
            contenuti = [
                prompt, 
                genai.types.Part.from_bytes(data=audio_p['bytes'], mime_type="audio/wav"),
                genai.types.Part.from_bytes(data=f1.getvalue(), mime_type="image/jpeg"),
                genai.types.Part.from_bytes(data=f2.getvalue(), mime_type="image/jpeg")
            ]

            response = client.models.generate_content(model="gemini-2.0-flash", contents=contenuti)
            risultato = json.loads(response.text.strip().replace('```json', '').replace('```', ''))
            
            st.session_state.storico.append({
                "frase": risultato.get("frase", "Pesata"),
                "audio": audio_p['bytes'], 
                "foto": [f1.getvalue(), f2.getvalue()],
                "json": risultato
            })

# --- 3. TABELLA STORICO ---
st.divider()
for item in reversed(st.session_state.storico):
    with st.expander(f"📦 {item['frase']}"):
        c_left, c_right = st.columns(2)
        with c_left:
            st.json(item['json'])
            st.audio(item['audio'])
        with c_right:
            st.image(item['foto'][0], width=200)
            st.image(item['foto'][1], width=200)
