"""Lê o controle direto de /dev/input, como o app Vibelight faz.

O leitor (EvdevGamepads.cs, GPLv3) vem do projeto
github.com/OpenstreamCo/Vibelight-for-Tizen, numa versão fixa.
"""
import urllib.request
from pathlib import Path

FONTE = ("https://raw.githubusercontent.com/OpenstreamCo/Vibelight-for-Tizen/"
         "75c3b8a6307c773a8687cf06cc937a268727fae0/"
         "Moonlight.Core/Input/EvdevGamepads.cs")


def trocar(caminho, antigo, novo):
    arq = Path(caminho)
    texto = arq.read_text(encoding="utf-8-sig")
    if texto.count(antigo) != 1:
        raise SystemExit(f"Trecho não encontrado em {caminho}: {antigo!r}")
    arq.write_text(texto.replace(antigo, novo), encoding="utf-8")


C = "native/tizen/tizen_platform.c"
CS = "app/Program.cs"

# 1. Leitor de controles e o que ele precisa do projeto original
with urllib.request.urlopen(FONTE, timeout=60) as r:
    Path("app/EvdevGamepads.cs").write_bytes(r.read())

Path("app/GamepadBridge.cs").write_text(r'''using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Moonlight.Core.Input;

namespace Moonlight.Core
{
    static class Log
    {
        public static void Info(string m) => Console.WriteLine(m);
        public static void Warn(string m) => Console.WriteLine(m);
    }

    static class Clock
    {
        static readonly Stopwatch W = Stopwatch.StartNew();
        public static long Milliseconds => W.ElapsedMilliseconds + 5000;
    }
}

namespace Moonlight.Core.Input
{
    [Flags]
    public enum GamepadButtons
    {
        None = 0,
        Up = 0x1, Down = 0x2, Left = 0x4, Right = 0x8,
        Start = 0x10, Back = 0x20, LeftStick = 0x40, RightStick = 0x80,
        LeftBumper = 0x100, RightBumper = 0x200, Guide = 0x400,
        A = 0x1000, B = 0x2000, X = 0x4000, Y = 0x8000,
    }

    public struct GamepadState
    {
        public GamepadButtons Buttons;
        public byte LeftTrigger, RightTrigger;
        public short LeftStickX, LeftStickY, RightStickX, RightStickY;

        public bool Equals(GamepadState o) =>
            Buttons == o.Buttons && LeftTrigger == o.LeftTrigger && RightTrigger == o.RightTrigger &&
            LeftStickX == o.LeftStickX && LeftStickY == o.LeftStickY &&
            RightStickX == o.RightStickX && RightStickY == o.RightStickY;
    }
}

namespace RetroArchTizen
{
    sealed class GamepadBridge
    {
        const string Lib = "libretroarch.so";

        [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)]
        static extern void ra_tizen_pad(int i, int connected, uint buttons,
            int lx, int ly, int rx, int ry);

        [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)]
        static extern void ra_tizen_msg(string message);

        readonly EvdevGamepads _pads = new EvdevGamepads();
        readonly object _lock = new object();
        readonly SortedDictionary<int, GamepadState> _states = new SortedDictionary<int, GamepadState>();
        System.Threading.Timer _report;

        public void Start()
        {
            _pads.Connected += (n, name) => Update(n, default(GamepadState));
            _pads.StateChanged += Update;
            _pads.Disconnected += n => { lock (_lock) { _states.Remove(n); Push(); } };
            _pads.Grab(true);
            _pads.Start();
            // Mostra na TV o que foi encontrado, para diagnóstico
            _report = new System.Threading.Timer(_ =>
            {
                foreach (var line in _pads.Diagnostics.Split('\n'))
                    ra_tizen_msg(line);
            }, null, 8000, System.Threading.Timeout.Infinite);
        }

        public void Grab(bool on) => _pads.Grab(on);

        void Update(int n, GamepadState s)
        {
            lock (_lock) { _states[n] = s; Push(); }
        }

        // Controles reais primeiro; o "virtual" da TV só se não houver real
        void Push()
        {
            var use = new List<GamepadState>();
            foreach (var p in _states) if (!_pads.IsVirtual(p.Key)) use.Add(p.Value);
            if (use.Count == 0) use.AddRange(_states.Values);

            for (int i = 0; i < 4; i++)
            {
                if (i >= use.Count) { ra_tizen_pad(i, 0, 0, 0, 0, 0, 0); continue; }
                var s = use[i];
                uint m = 0;
                void Map(GamepadButtons b, int id) { if ((s.Buttons & b) != 0) m |= 1u << id; }
                Map(GamepadButtons.A, 0); Map(GamepadButtons.X, 1); Map(GamepadButtons.Back, 2);
                Map(GamepadButtons.Start, 3); Map(GamepadButtons.Up, 4); Map(GamepadButtons.Down, 5);
                Map(GamepadButtons.Left, 6); Map(GamepadButtons.Right, 7); Map(GamepadButtons.B, 8);
                Map(GamepadButtons.Y, 9); Map(GamepadButtons.LeftBumper, 10);
                Map(GamepadButtons.RightBumper, 11); Map(GamepadButtons.LeftStick, 14);
                Map(GamepadButtons.RightStick, 15); Map(GamepadButtons.Guide, 16);
                if (s.LeftTrigger > 100) m |= 1u << 12;
                if (s.RightTrigger > 100) m |= 1u << 13;
                // O leitor usa Y positivo para cima; o RetroArch, para baixo
                ra_tizen_pad(i, 1, m, s.LeftStickX, Flip(s.LeftStickY),
                             s.RightStickX, Flip(s.RightStickY));
            }
        }

        static int Flip(short v) => Math.Min(32767, -(int)v);
    }
}
''', encoding="utf-8")

# 2. Projeto: código "unsafe" e C# recente
trocar("app/RetroArch.csproj", "<Nullable>disable</Nullable>",
       "<Nullable>disable</Nullable>\n    <LangVersion>latest</LangVersion>\n"
       "    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>")

# 3. Inicia a leitura junto com o RetroArch
trocar(CS, "            _started = true;\n",
       "            _started = true;\n            _gamepads.Start();\n")
trocar(CS, "        private static extern void ra_tizen_quit();\n",
       "        private static extern void ra_tizen_quit();\n\n"
       "        private readonly GamepadBridge _gamepads = new GamepadBridge();\n")

# Solta o controle quando o app sai da frente
prog = Path(CS).read_text(encoding="utf-8-sig")
for chamada, ligado in (("ra_tizen_pause();", "false"), ("ra_tizen_resume();", "true")):
    linhas = prog.split("\n")
    for i, l in enumerate(linhas):
        if chamada in l and "extern" not in l:
            linhas[i] = l.replace(chamada, f"{{ _gamepads.Grab({ligado}); {chamada} }}")
    prog = "\n".join(linhas)
Path(CS).write_text(prog, encoding="utf-8")

# 4. Lado nativo
trocar(C, "void ra_tizen_resume(void) { g_tz.focus = true;  }\n",
       """void ra_tizen_resume(void) { g_tz.focus = true;  }

void runloop_msg_queue_push(const char *msg, size_t len, unsigned prio,
      unsigned duration, bool flush, char *title, int icon, int category);

void ra_tizen_msg(const char *m)
{
   runloop_msg_queue_push(m, strlen(m), 10, 300, false, NULL, 0, 0);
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

# Se a TV mandar o direcional como tecla, soma ao jogador 1
trocar(C, "   pads[port].connected = true;\n",
       "   if (port > 0)\n      pads[0].buttons |= g_tz.remote_buttons;\n"
       "   pads[port].connected = true;\n")

trocar("native/tizen/exports.map", "      ra_tizen_quit;\n",
       "      ra_tizen_quit;\n      ra_tizen_pad;\n      ra_tizen_msg;\n")

print("Leitura direta do gamepad aplicada.")
