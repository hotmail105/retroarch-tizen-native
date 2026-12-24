"""Mostra na tela do RetroArch o que a TV envia a cada botão."""
from pathlib import Path

arquivo = Path("native/tizen/tizen_platform.c")
codigo = arquivo.read_text()


def trocar(antigo, novo):
    global codigo
    if codigo.count(antigo) != 1:
        raise SystemExit(f"Trecho não encontrado: {antigo!r}")
    codigo = codigo.replace(antigo, novo)


FUNCAO = """void runloop_msg_queue_push(const char *msg, size_t len, unsigned prio,
      unsigned duration, bool flush, char *title, int icon, int category);

static void diag(const char *tipo, const char *nome, int num, double valor)
{
   char m[128];
   snprintf(m, sizeof(m), "%s %s %d = %.2f", tipo, nome ? nome : "", num, valor);
   runloop_msg_queue_push(m, strlen(m), 10, 180, true, NULL, 0, 0);
}

static Eina_Bool on_key("""

trocar("static Eina_Bool on_key(", FUNCAO)

trocar("   tizen_key_event_t ev;\n\n   if (tv && tv->btn >= 0)",
       "   tizen_key_event_t ev;\n\n"
       "   if (pressed)\n"
       "      diag(\"TECLA\", k->keyname, (int)k->keycode, 1);\n\n"
       "   if (tv && tv->btn >= 0)")

trocar("         int b = joy_button_map(j->button.index);\n",
       "         int b = joy_button_map(j->button.index);\n"
       "         if (j->button.value > 0.5)\n"
       "            diag(\"BOTAO\", \"\", (int)j->button.index, j->button.value);\n")

trocar("      case ECORE_EVENT_JOYSTICK_EVENT_TYPE_AXIS:\n",
       "      case ECORE_EVENT_JOYSTICK_EVENT_TYPE_AXIS:\n"
       "         if (j->axis.value > 0.5 || j->axis.value < -0.5)\n"
       "            diag(\"EIXO\", \"\", (int)j->axis.index, j->axis.value);\n")

arquivo.write_text(codigo)
print("Diagnóstico aplicado.")
