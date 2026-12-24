"""Lê o controle pela API de gamepad da Samsung (Tizen.TV.Accessory).

Rode antes de native/apply.py.
"""
from pathlib import Path


def trocar(caminho, antigo, novo):
    arq = Path(caminho)
    texto = arq.read_text(encoding="utf-8-sig")
    if texto.count(antigo) != 1:
        raise SystemExit(f"Trecho não encontrado em {caminho}: {antigo!r}")
    arq.write_text(texto.replace(antigo, novo), encoding="utf-8")


C = "native/tizen/tizen_platform.c"
CS = "app/Program.cs"

# 1. Lado nativo: recebe o estado do controle
trocar(C, "void ra_tizen_resume(void) { g_tz.focus = true;  }\n",
       """void ra_tizen_resume(void) { g_tz.focus = true;  }

void runloop_msg_queue_push(const char *msg, size_t len, unsigned prio,
      unsigned duration, bool flush, char *title, int icon, int category);

void ra_tizen_msg(const char *m)
{
   runloop_msg_queue_push(m, strlen(m), 10, 300, true, NULL, 0, 0);
}

void ra_tizen_pad(int i, int connected, uint32_t buttons,
      int lx, int ly, int rx, int ry)
{
   if (i < 0 || i >= TIZEN_MAX_REAL_PADS)
      return;
   pthread_mutex_lock(&g_tz.lock);
   g_tz.pads[i].connected = connected != 0;
   g_tz.pads[i].buttons   = buttons;
   g_tz.pads[i].axes[0]   = (int16_t)lx;
   g_tz.pads[i].axes[1]   = (int16_t)ly;
   g_tz.pads[i].axes[2]   = (int16_t)rx;
   g_tz.pads[i].axes[3]   = (int16_t)ry;
   snprintf(g_tz.pads[i].name, sizeof(g_tz.pads[i].name), "Tizen Gamepad");
   pthread_mutex_unlock(&g_tz.lock);
}
""")

trocar("native/tizen/exports.map", "      ra_tizen_quit;\n",
       "      ra_tizen_quit;\n      ra_tizen_pad;\n      ra_tizen_msg;\n")

# 2. Pacote da Samsung
trocar("app/RetroArch.csproj", "</Project>", """  <ItemGroup>
    <PackageReference Include="Tizen.NET.TV" Version="4.4.0.1341">
      <ExcludeAssets>Runtime</ExcludeAssets>
    </PackageReference>
  </ItemGroup>

</Project>""")

# 3. Lado C#: lê o controle e envia ao RetroArch
trocar(CS, "using Tizen.Applications;\n",
       "using Tizen.Applications;\nusing Tizen.TV.Accessory;\n")

trocar(CS, "        private static extern void ra_tizen_quit();\n",
       """        private static extern void ra_tizen_quit();

        [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)]
        private static extern void ra_tizen_pad(int i, int connected, uint buttons,
            int lx, int ly, int rx, int ry);

        [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)]
        private static extern void ra_tizen_msg(string message);

        private static uint Bit(ButtonState s, int id) =>
            s == ButtonState.Pressed ? 1u << id : 0u;

        private static int Axis(float v) =>
            (int)(Math.Max(-1f, Math.Min(1f, v)) * 32767);

        private async void PollPads()
        {
            var seen = new bool[4];
            try
            {
                int max = Math.Min(4, GamePad.MaximumGamePadCount);
                while (true)
                {
                    for (int i = 0; i < max; i++)
                    {
                        var s = GamePad.GetState((PlayerIndex)i);
                        if (!s.IsConnected)
                        {
                            if (seen[i]) ra_tizen_pad(i, 0, 0, 0, 0, 0, 0);
                            seen[i] = false;
                            continue;
                        }
                        if (!seen[i]) ra_tizen_msg("Controle lido pela API Samsung");
                        seen[i] = true;

                        var b = s.Buttons;
                        uint m = Bit(b.A, 0) | Bit(b.X, 1) | Bit(b.Back, 2)
                            | Bit(b.Start, 3) | Bit(s.DPad.Up, 4)
                            | Bit(s.DPad.Down, 5) | Bit(s.DPad.Left, 6)
                            | Bit(s.DPad.Right, 7) | Bit(b.B, 8) | Bit(b.Y, 9)
                            | Bit(b.LeftShoulder, 10) | Bit(b.RightShoulder, 11)
                            | (s.Triggers.Left > 0.5f ? 1u << 12 : 0u)
                            | (s.Triggers.Right > 0.5f ? 1u << 13 : 0u)
                            | Bit(b.LeftStick, 14) | Bit(b.RightStick, 15);

                        ra_tizen_pad(i, 1, m,
                            Axis(s.ThumbSticks.Left.X), Axis(-s.ThumbSticks.Left.Y),
                            Axis(s.ThumbSticks.Right.X), Axis(-s.ThumbSticks.Right.Y));
                    }
                    await Task.Delay(8);
                }
            }
            catch (Exception e)
            {
                Log.Error(Tag, "gamepad: " + e);
                ra_tizen_msg("Erro no controle: " + e.GetType().Name);
            }
        }
""")

trocar(CS, "            _started = true;\n",
       "            _started = true;\n            PollPads();\n")

print("Suporte a gamepad aplicado.")
