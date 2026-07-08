import os
import gradio as gr

from italian_agents.memory_store import load_memory, memory_to_display, memory_summary_cards
from italian_agents.settings_store import load_settings, save_ui_settings
from italian_agents.speech_engine import transcribe_to_text
from italian_agents.reports import create_session_report
from italian_agents.diagnostics import run_diagnostics, test_ollama_generation, test_piper_voice
from italian_agents.tutor_core import (
    welcome_history, chat_turn, voice_chat_turn, start_daily_coach,
    practice_weak_point, reset_chat, reset_memory_and_cards,
)

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
APP_SETTINGS = load_settings()

CUSTOM_CSS = """
:root { --bg0:#0b1020; --bg1:#111827; --panel:rgba(255,255,255,.075); --panel2:rgba(255,255,255,.105); --line:rgba(255,255,255,.12); --text:#f8fafc; --muted:#a8b3c7; --shadow:0 18px 60px rgba(0,0,0,.35); }
.gradio-container { max-width:1600px!important; margin:auto!important; background:radial-gradient(circle at top left,rgba(56,189,248,.22),transparent 32%),radial-gradient(circle at top right,rgba(34,197,94,.12),transparent 30%),linear-gradient(135deg,var(--bg0),var(--bg1))!important; color:var(--text)!important; }
#hero { border:1px solid var(--line); border-radius:28px; padding:26px 30px; margin:12px 0 18px 0; background:linear-gradient(135deg,rgba(255,255,255,.12),rgba(255,255,255,.04)); box-shadow:var(--shadow); }
#hero h1 { margin:0; font-size:2.2rem; color:#fff; }
#hero p { margin:8px 0 0 0; color:var(--muted); }
#hero .pill { display:inline-block; margin-top:14px; margin-right:8px; padding:7px 11px; border:1px solid var(--line); border-radius:999px; background:rgba(255,255,255,.07); color:#dbeafe; font-size:.85rem; }
.glass { background:var(--panel)!important; border:1px solid var(--line)!important; border-radius:26px!important; padding:16px!important; box-shadow:var(--shadow)!important; }
.mini-card { background:var(--panel2)!important; border:1px solid var(--line)!important; border-radius:20px!important; padding:13px!important; }
.metric-title { font-size:.78rem; color:var(--muted); margin-bottom:5px; }
.metric-value { color:white; font-weight:800; font-size:1.02rem; line-height:1.25; }
#status-strip { border:1px solid var(--line); border-radius:18px; padding:12px 14px; background:rgba(255,255,255,.07); color:#dbeafe; }
#memory-box,#report-box { max-height:430px; overflow-y:auto; padding:8px; }
button, textarea, input, select { border-radius:16px!important; }
label,.label-wrap span { color:#dbeafe!important; font-weight:700!important; }
footer { display:none!important; }
"""

memory_initial = load_memory()
level_card_initial, topic_card_initial, weak_card_initial, vocab_card_initial = memory_summary_cards(memory_initial)

with gr.Blocks(title="Local Intelligent Italian Tutor", css=CUSTOM_CSS, theme=gr.themes.Monochrome(primary_hue="sky", secondary_hue="slate", neutral_hue="slate")) as demo:
    gr.HTML("""
<div id="hero">
  <h1>Local Intelligent Italian Tutor</h1>
  <p>Private local Italian coach with memory, Daily Coach, voice input, Piper speech, diagnostics, and sessions.</p>
  <span class="pill">Ollama local</span><span class="pill">Piper voice</span><span class="pill">Whisper STT</span><span class="pill">Local memory</span>
</div>
""")
    with gr.Row():
        level_card = gr.HTML(level_card_initial, elem_classes=["mini-card"])
        topic_card = gr.HTML(topic_card_initial, elem_classes=["mini-card"])
        weak_card = gr.HTML(weak_card_initial, elem_classes=["mini-card"])
        vocab_card = gr.HTML(vocab_card_initial, elem_classes=["mini-card"])

    status_box = gr.Markdown("Ready.", elem_id="status-strip")

    with gr.Row():
        with gr.Column(scale=7, elem_classes=["glass"]):
            chatbot = gr.Chatbot(value=welcome_history(), label="Conversation", height=520, type="messages")
            audio_output = gr.Audio(label="Tutor voice", type="filepath", autoplay=True)
            user_input = gr.Textbox(label="Message", placeholder="Type in Italian, English, or mixed language.", lines=2)
            with gr.Row():
                send_button = gr.Button("Send", variant="primary")
                daily_button = gr.Button("Daily Coach")
                weak_button = gr.Button("Weak Point")
                clear_button = gr.Button("Clear")

        with gr.Column(scale=3, elem_classes=["glass"]):
            with gr.Tabs():
                with gr.Tab("Coach"):
                    mode = gr.Dropdown(["normal", "correction", "roleplay", "recommendation"], value=APP_SETTINGS["mode"], label="Mode")
                    level = gr.Dropdown(["auto", "A1 beginner", "A2 beginner", "A2 elementary", "B1 intermediate", "B2 upper-intermediate"], value=APP_SETTINGS["level"], label="Level")
                    topic = gr.Textbox(label="Topic", value=APP_SETTINGS["topic"], placeholder="Leave empty to continue from memory.")
                    temperature = gr.Slider(0.0, 1.0, value=APP_SETTINGS["temperature"], step=0.05, label="Creativity")
                    max_tokens = gr.Slider(100, 500, value=APP_SETTINGS["max_tokens"], step=20, label="Answer length")
                    memory_interval = gr.Slider(1, 6, value=APP_SETTINGS["memory_interval"], step=1, label="Memory update interval")
                    fast_mode = gr.Checkbox(value=APP_SETTINGS["fast_mode"], label="Fast mode")
                with gr.Tab("Voice"):
                    voice_enabled = gr.Checkbox(value=APP_SETTINGS["voice_enabled"], label="Speak reply")
                    voice_length = gr.Dropdown(["short", "medium", "long"], value=APP_SETTINGS["voice_length"], label="Speech length")
                    piper_length_scale = gr.Slider(0.95, 1.60, value=APP_SETTINGS["piper_length_scale"], step=0.05, label="Speech slowness")
                    microphone_input = gr.Audio(label="Record voice", sources=["microphone"], type="filepath")
                    with gr.Row():
                        transcribe_button = gr.Button("Transcribe")
                        voice_send_button = gr.Button("Send Voice", variant="primary")
                with gr.Tab("Memory"):
                    memory_box = gr.Markdown(value=memory_to_display(load_memory()), elem_id="memory-box")
                    reset_memory_button = gr.Button("Reset Memory")
                with gr.Tab("Report"):
                    report_button = gr.Button("Create Report", variant="primary")
                    report_box = gr.Markdown("No report yet.", elem_id="report-box")
                with gr.Tab("Diagnostics"):
                    diagnostics_button = gr.Button("Run Diagnostics", variant="primary")
                    ollama_test_button = gr.Button("Test Ollama Speed")
                    piper_test_button = gr.Button("Test Piper Voice")
                    diagnostics_audio = gr.Audio(label="Diagnostic voice", type="filepath", autoplay=True)
                    diagnostics_box = gr.Markdown("No diagnostics yet.", elem_id="report-box")
                with gr.Tab("Settings"):
                    save_settings_button = gr.Button("Save Settings", variant="primary")
                    settings_status = gr.Markdown("")

    common_inputs = [user_input, chatbot, mode, level, topic, temperature, max_tokens, voice_enabled, piper_length_scale, voice_length, memory_interval, fast_mode]
    common_outputs = [chatbot, audio_output, user_input, memory_box, level_card, topic_card, weak_card, vocab_card, status_box]

    send_button.click(chat_turn, inputs=common_inputs, outputs=common_outputs)
    user_input.submit(chat_turn, inputs=common_inputs, outputs=common_outputs)
    daily_button.click(start_daily_coach, inputs=[chatbot, level, topic, temperature, max_tokens, voice_enabled, piper_length_scale, voice_length, memory_interval, fast_mode], outputs=common_outputs)
    weak_button.click(practice_weak_point, inputs=[chatbot, level, topic, temperature, max_tokens, voice_enabled, piper_length_scale, voice_length, memory_interval, fast_mode], outputs=common_outputs)
    transcribe_button.click(transcribe_to_text, inputs=[microphone_input], outputs=[user_input])
    voice_send_button.click(voice_chat_turn, inputs=[microphone_input, chatbot, mode, level, topic, temperature, max_tokens, voice_enabled, piper_length_scale, voice_length, memory_interval, fast_mode], outputs=common_outputs)
    clear_button.click(reset_chat, inputs=[], outputs=common_outputs)
    reset_memory_button.click(reset_memory_and_cards, inputs=[], outputs=[memory_box, level_card, topic_card, weak_card, vocab_card, status_box])
    report_button.click(create_session_report, inputs=[chatbot], outputs=[report_box])
    diagnostics_button.click(run_diagnostics, inputs=[], outputs=[diagnostics_box])
    ollama_test_button.click(test_ollama_generation, inputs=[], outputs=[diagnostics_box])
    piper_test_button.click(test_piper_voice, inputs=[], outputs=[diagnostics_audio, diagnostics_box])
    save_settings_button.click(save_ui_settings, inputs=[mode, level, topic, temperature, max_tokens, memory_interval, voice_enabled, voice_length, piper_length_scale, fast_mode], outputs=[settings_status])

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860, share=False)
