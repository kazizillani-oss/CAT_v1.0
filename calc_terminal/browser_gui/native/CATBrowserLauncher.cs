using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("CAT Browser")]
[assembly: AssemblyDescription("CAT Browser — Lightweight Agent-Ready Web Browser")]
[assembly: AssemblyConfiguration("")]
[assembly: AssemblyCompany("CAT")]
[assembly: AssemblyProduct("CAT Browser")]
[assembly: AssemblyCopyright("Copyright (c) CAT")]
[assembly: AssemblyTrademark("CAT")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

namespace CATBrowserHost
{
    internal static class Native
    {
        public const uint LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR = 0x00000100;
        public const uint LOAD_LIBRARY_SEARCH_DEFAULT_DIRS = 0x00001000;
        public const uint LOAD_WITH_ALTERED_SEARCH_PATH = 0x00000008;

        [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
        public static extern int SetCurrentProcessExplicitAppUserModelID(string AppID);

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        public static extern bool SetDllDirectoryW(string lpPathName);

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        public static extern IntPtr LoadLibraryExW(string lpFileName, IntPtr hFile, uint dwFlags);

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Ansi)]
        public static extern IntPtr GetProcAddress(IntPtr hModule, string procName);

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        public delegate void PyInitializeDelegate();

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        public delegate int PyRunSimpleStringDelegate(byte[] utf8Code);

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        public delegate int PyFinalizeExDelegate();
    }

    internal static class Program
    {
        private const string AppUserModelId = "CAT.Browser.App.v1";

        private static string ExtractJsonString(string json, string key)
        {
            if (string.IsNullOrEmpty(json)) return null;
            string token = "\"" + key + "\"";
            int idx = json.IndexOf(token, StringComparison.Ordinal);
            if (idx < 0) return null;
            int colon = json.IndexOf(':', idx + token.Length);
            if (colon < 0) return null;
            int q1 = json.IndexOf('"', colon + 1);
            if (q1 < 0) return null;
            var sb = new StringBuilder();
            bool esc = false;
            for (int i = q1 + 1; i < json.Length; i++)
            {
                char c = json[i];
                if (esc)
                {
                    if (c == 'n') sb.Append('\n');
                    else if (c == 'r') sb.Append('\r');
                    else if (c == 't') sb.Append('\t');
                    else sb.Append(c);
                    esc = false;
                }
                else if (c == '\\')
                {
                    esc = true;
                }
                else if (c == '"')
                {
                    return sb.ToString();
                }
                else
                {
                    sb.Append(c);
                }
            }
            return null;
        }

        private static List<string> ExtractJsonStringArray(string json, string key)
        {
            var result = new List<string>();
            if (string.IsNullOrEmpty(json)) return result;
            string token = "\"" + key + "\"";
            int idx = json.IndexOf(token, StringComparison.Ordinal);
            if (idx < 0) return result;
            int open = json.IndexOf('[', idx + token.Length);
            if (open < 0) return result;
            int close = -1;
            bool inStr = false;
            bool esc = false;
            for (int i = open + 1; i < json.Length; i++)
            {
                char c = json[i];
                if (inStr)
                {
                    if (esc) esc = false;
                    else if (c == '\\') esc = true;
                    else if (c == '"') inStr = false;
                }
                else
                {
                    if (c == '"') inStr = true;
                    else if (c == ']') { close = i; break; }
                }
            }
            if (close < 0) return result;
            string inner = json.Substring(open + 1, close - open - 1);
            inStr = false;
            esc = false;
            var cur = new StringBuilder();
            for (int i = 0; i < inner.Length; i++)
            {
                char c = inner[i];
                if (!inStr)
                {
                    if (c == '"') { inStr = true; cur.Length = 0; }
                }
                else
                {
                    if (esc)
                    {
                        if (c == 'n') cur.Append('\n');
                        else if (c == 'r') cur.Append('\r');
                        else if (c == 't') cur.Append('\t');
                        else cur.Append(c);
                        esc = false;
                    }
                    else if (c == '\\') esc = true;
                    else if (c == '"') { inStr = false; result.Add(cur.ToString()); }
                    else cur.Append(c);
                }
            }
            return result;
        }

        private static string PyQuote(string s)
        {
            if (s == null) return "''";
            return "'" + s.Replace("\\", "\\\\").Replace("'", "\\'").Replace("\r", "\\r").Replace("\n", "\\n") + "'";
        }

        private static void WriteLog(string msg)
        {
            try
            {
                string logDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "CATBrowser");
                Directory.CreateDirectory(logDir);
                File.AppendAllText(
                    Path.Combine(logDir, "launcher.log"),
                    DateTime.UtcNow.ToString("o") + " " + msg + Environment.NewLine,
                    Encoding.UTF8);
            }
            catch { }
        }

        private static string FindPythonHome(string appDir, string cfgJson)
        {
            var candidates = new List<string>();
            string envHome = Environment.GetEnvironmentVariable("CAT_PYTHON_HOME");
            if (!string.IsNullOrEmpty(envHome)) candidates.Add(envHome);
            candidates.Add(Path.Combine(appDir, "python"));
            string cfgHome = ExtractJsonString(cfgJson, "python_home");
            if (!string.IsNullOrEmpty(cfgHome)) candidates.Add(cfgHome);
            string localApp = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            candidates.Add(Path.Combine(localApp, "Programs", "Python", "Python312"));
            candidates.Add(@"C:\Python312");
            candidates.Add(@"C:\Program Files\Python312");

            foreach (string dir in candidates)
            {
                try
                {
                    if (!string.IsNullOrEmpty(dir) &&
                        dir.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) < 0 &&
                        File.Exists(Path.Combine(dir, "python312.dll")))
                    {
                        return dir;
                    }
                }
                catch { }
            }
            return null;
        }

        private static int FallbackLaunch(string appDir, string cfgJson, string[] args)
        {
            string pyw = ExtractJsonString(cfgJson, "pythonw_exe");
            if (string.IsNullOrEmpty(pyw) || !File.Exists(pyw))
            {
                pyw = "pythonw.exe";
            }
            string libDir = Path.Combine(appDir, "lib");
            string existingPp = Environment.GetEnvironmentVariable("PYTHONPATH") ?? "";
            var psi = new System.Diagnostics.ProcessStartInfo();
            psi.FileName = pyw;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            var argSb = new StringBuilder("-m calc_terminal.browser_gui");
            foreach (string a in args)
            {
                argSb.Append(" \"");
                argSb.Append(a.Replace("\"", "\\\""));
                argSb.Append("\"");
            }
            psi.Arguments = argSb.ToString();
            psi.EnvironmentVariables["PYTHONPATH"] = string.IsNullOrEmpty(existingPp)
                ? libDir
                : libDir + ";" + existingPp;
            psi.EnvironmentVariables["CAT_BROWSER_EXE"] = Assembly.GetExecutingAssembly().Location;
            System.Diagnostics.Process.Start(psi);
            return 0;
        }

        [STAThread]
        private static int Main(string[] args)
        {
            try
            {
                Native.SetCurrentProcessExplicitAppUserModelID(AppUserModelId);
            }
            catch { }

            string exePath = Assembly.GetExecutingAssembly().Location;
            string appDir = Path.GetDirectoryName(exePath) ?? AppDomain.CurrentDomain.BaseDirectory;
            string cfgPath = Path.Combine(appDir, "browser_runtime.json");
            string cfgJson = "";
            try
            {
                if (File.Exists(cfgPath)) cfgJson = File.ReadAllText(cfgPath, Encoding.UTF8);
            }
            catch { }

            string pyHome = FindPythonHome(appDir, cfgJson);
            if (pyHome == null)
            {
                WriteLog("No unpackaged python312.dll found; falling back to pythonw.exe.");
                try { return FallbackLaunch(appDir, cfgJson, args); }
                catch (Exception ex)
                {
                    WriteLog("Fallback failed: " + ex);
                    MessageBox.Show("CAT Browser could not locate Python 3.12.\n" + ex.Message,
                        "CAT Browser", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return 2;
                }
            }

            string dllPath = Path.Combine(pyHome, "python312.dll");
            try
            {
                Native.SetDllDirectoryW(pyHome);
                Environment.SetEnvironmentVariable("PYTHONHOME", pyHome);
                Environment.SetEnvironmentVariable("CAT_BROWSER_EXE", exePath);
                Environment.SetEnvironmentVariable("PYTHONUTF8", "1");

                string libDir = Path.Combine(appDir, "lib");
                string existingPp = Environment.GetEnvironmentVariable("PYTHONPATH") ?? "";
                if (!string.IsNullOrEmpty(existingPp))
                    Environment.SetEnvironmentVariable("PYTHONPATH", libDir + ";" + existingPp);
                else
                    Environment.SetEnvironmentVariable("PYTHONPATH", libDir);

                IntPtr hMod = Native.LoadLibraryExW(dllPath, IntPtr.Zero, Native.LOAD_WITH_ALTERED_SEARCH_PATH);
                if (hMod == IntPtr.Zero)
                    hMod = Native.LoadLibraryExW(dllPath, IntPtr.Zero, 0);
                if (hMod == IntPtr.Zero)
                {
                    int err = Marshal.GetLastWin32Error();
                    WriteLog("LoadLibraryExW failed for " + dllPath + " err=" + err);
                    return FallbackLaunch(appDir, cfgJson, args);
                }

                IntPtr pInit = Native.GetProcAddress(hMod, "Py_Initialize");
                IntPtr pRun = Native.GetProcAddress(hMod, "PyRun_SimpleString");
                IntPtr pFin = Native.GetProcAddress(hMod, "Py_FinalizeEx");
                if (pInit == IntPtr.Zero || pRun == IntPtr.Zero)
                {
                    WriteLog("Missing Python C API symbols in " + dllPath);
                    return FallbackLaunch(appDir, cfgJson, args);
                }

                var pyInit = (Native.PyInitializeDelegate)Marshal.GetDelegateForFunctionPointer(pInit, typeof(Native.PyInitializeDelegate));
                var pyRun = (Native.PyRunSimpleStringDelegate)Marshal.GetDelegateForFunctionPointer(pRun, typeof(Native.PyRunSimpleStringDelegate));

                pyInit();

                var extraPaths = new List<string>();
                if (Directory.Exists(libDir)) extraPaths.Add(libDir);
                foreach (string sp in ExtractJsonStringArray(cfgJson, "site_packages"))
                {
                    if (!string.IsNullOrEmpty(sp) && Directory.Exists(sp) && !extraPaths.Contains(sp))
                        extraPaths.Add(sp);
                }

                var sb = new StringBuilder();
                sb.AppendLine("import os, sys, traceback");
                sb.AppendLine("if sys.stdout is None: sys.stdout = open(os.devnull, 'w', encoding='utf-8')");
                sb.AppendLine("if sys.stderr is None: sys.stderr = open(os.devnull, 'w', encoding='utf-8')");
                sb.AppendLine("try:");
                sb.AppendLine("    _cat_exe = " + PyQuote(exePath));
                sb.AppendLine("    os.environ['CAT_BROWSER_EXE'] = _cat_exe");
                sb.AppendLine("    _cat_paths = [");
                foreach (string p in extraPaths) sb.AppendLine("        " + PyQuote(p) + ",");
                sb.AppendLine("    ]");
                sb.AppendLine("    for _p in reversed(_cat_paths):");
                sb.AppendLine("        if _p and os.path.isdir(_p) and _p not in sys.path:");
                sb.AppendLine("            sys.path.insert(0, _p)");
                sb.AppendLine("    sys.argv = [");
                sb.AppendLine("        _cat_exe,");
                foreach (string a in args) sb.AppendLine("        " + PyQuote(a) + ",");
                sb.AppendLine("    ]");
                sb.AppendLine("    from calc_terminal.browser_gui.wry_browser import main as _cat_main");
                sb.AppendLine("    _cat_main()");
                sb.AppendLine("except SystemExit:");
                sb.AppendLine("    pass");
                sb.AppendLine("except Exception:");
                sb.AppendLine("    _ld = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'CATBrowser')");
                sb.AppendLine("    os.makedirs(_ld, exist_ok=True)");
                sb.AppendLine("    _txt = traceback.format_exc()");
                sb.AppendLine("    with open(os.path.join(_ld, 'launcher.log'), 'a', encoding='utf-8') as _f:");
                sb.AppendLine("        _f.write(_txt + '\\n')");
                sb.AppendLine("    raise");

                // Null-terminated UTF-8 payload for PyRun_SimpleString
                byte[] utf8 = Encoding.UTF8.GetBytes(sb.ToString() + "\0");
                int rc = pyRun(utf8);

                if (pFin != IntPtr.Zero)
                {
                    try
                    {
                        var pyFin = (Native.PyFinalizeExDelegate)Marshal.GetDelegateForFunctionPointer(pFin, typeof(Native.PyFinalizeExDelegate));
                        pyFin();
                    }
                    catch { }
                }

                if (rc != 0)
                {
                    WriteLog("PyRun_SimpleString returned " + rc);
                    return rc;
                }
                return 0;
            }
            catch (Exception ex)
            {
                WriteLog("Fatal launcher exception: " + ex);
                MessageBox.Show("CAT Browser failed to start.\n" + ex.Message,
                    "CAT Browser", MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }
    }
}
