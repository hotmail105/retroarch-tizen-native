"""Faz o Voltar do remoto (e o círculo do DualSense) voltar nos menus.

Envia também a tecla Backspace quando chega XF86Back.
"""
from pathlib import Path

arquivo = Path("native/tizen/tizen_platform.c")
codigo = arquivo.read_text()

antigo = "   if (tv && tv->btn >= 0)\n"
novo = """   if (!strcmp(k->keyname, "XF86Back"))
   {
      memset(&ev, 0, sizeof(ev));
      ev.pressed = pressed;
      ev.rk      = RETROK_BACKSPACE;
      push_key(&ev);
   }

""" + antigo

if codigo.count(antigo) != 1:
    raise SystemExit("Trecho não encontrado")

arquivo.write_text(codigo.replace(antigo, novo))
print("Correção do Voltar aplicada.")
