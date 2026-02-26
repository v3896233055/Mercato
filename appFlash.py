import streamlit as st
import json
from google import genai
from streamlit_mic_recorder import mic_recorder

# Usa i Secrets per la chiave API
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

st.set_page_config(page_title="Pesatore Ortofrutta", layout="wide")

if 'cliente' not in st.session_state: st.session_state.cliente = None
if 'storico' not in st.session_state: st.session_state.storico = []

# --- 1. GESTIONE CLIENTE ---
with st.sidebar:
    if st.session_state.cliente:
        st.success(f"📍 Cliente: {st.session_state.cliente}")
        if st.button("Cambia Cliente"): 
            st.session_state.cliente = None
            st.rerun()

st.title("🍏 Pesatura Web Mobile")

# Se non c'è il cliente, lo impostiamo con la voce
if not st.session_state.cliente:
    st.subheader("Configurazione Iniziale")
    st.info("Premi il microfono e dì 'Segna [Nome]'")
    audio_init = mic_recorder(start_prompt="🎤 Attiva Cliente", stop_prompt="🛑 Stop", key='init')
    if audio_init:
        try:
            res = client.models.generate_content(
                model="gemini-2.0-flash", 
                contents=["Estrai solo il nome proprio:", genai.types.Part.from_bytes(data=audio_init['bytes'], mime_type="audio/wav")]
            )
            st.session_state.cliente = res.text.strip()
            st.rerun()
        except:
            st.error("Riprova, non ho capito il nome.")

# --- 2. AREA PESATA (Attiva solo se c'è un cliente) ---
else:
    st.write(f"### 🛒 Stai pesando per: **{st.session_state.cliente}**")
    
    # IMPORTANTE: Su mobile bisogna cliccare questi tasti per attivare le camere
    col1, col2 = st.columns(2)
    with col1:
        f1 = st.camera_input("📸 Foto Etichetta/Marca")
    with col2:
        f2 = st.camera_input("📸 Foto Contenuto/Casse")

    st.write("---")
    st.write("### 🎤 Registra l'audio della pesata")
    audio_p = mic_recorder(start_prompt="🔴 Inizia a parlare", stop_prompt="✅ Fine e Analizza", key='pesata')

    # L'analisi parte SOLO se abbiamo Audio + Foto 1 + Foto 2
    if audio_p and f1 and f2:
        with st.spinner("Gemini sta incrociando i dati delle camere e della voce..."):
            prompt = f"""
            Analizza questa pesata per il cliente {st.session_state.cliente}.
            - Estrai Prodotto, Varietà, Marca, Quantità e Peso (kg).
            - Controlla se le foto confermano quello che dice l'audio.
            Restituisci JSON:
            {{
              "cliente": "{st.session_state.cliente}",
              "prodotto": "str", "varieta": "str", "marca": "str", 
              "peso": float, "casse": int, "frase": "str"
            }}
            """
            
            contenuti = [
                prompt,
                genai.types.Part.from_bytes(data=audio_p['bytes'], mime_type="audio/wav"),
                genai.types.Part.from_bytes(data=f1.getvalue(), mime_type="image/jpeg"),
                genai.types.Part.from_bytes(data=f2.getvalue(), mime_type="image/jpeg")
            ]

try:
                # Chiamata a Gemini
                response = client.models.generate_content(model="gemini-2.0-flash", contents=contenuti)
                testo_risposta = response.text.strip()
                
                # PULIZIA DEL TESTO (Rimuove ```json e altre scritte)
                if "{" in testo_risposta:
                    testo_pulito = testo_risposta[testo_risposta.find("{"):testo_risposta.rfind("}")+1]
                    risultato = json.loads(testo_pulito)
                    
                    # Salvataggio nello storico
                    st.session_state.storico.append({
                        "frase": risultato.get("frase", "Pesata"),
                        "audio": audio_p['bytes'],
                        "foto": [f1.getvalue(), f2.getvalue()],
                        "json": risultato
                    })
                    st.success("Analisi completata!")
                else:
                    st.error(f"Gemini non ha restituito un formato valido. Risposta: {testo_risposta}")

            except Exception as e:
                st.error(f"Errore durante l'analisi: {e}")
# --- 3. STORICO ---
if st.session_state.storico:
    st.divider()
    st.subheader("📋 Storico Pesate")
    for item in reversed(st.session_state.storico):
        with st.expander(f"📦 {item['frase']}"):
            c_dati, c_foto = st.columns([1, 1])
            with c_dati:
                st.json(item['json'])
                st.audio(item['audio'])
            with c_foto:
                st.image(item['foto'][0], caption="Marca", width=250)
                st.image(item['foto'][1], caption="Contenuto", width=250)

