using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Management;
using System.Text;
using System.Threading;

namespace OslUpdater
{
    internal sealed class UpdateJob
    {
        public string Root = "";
        public string Stage = "";
        public string Pending = "";
        public string Log = "";
        public int WaitPid = 0;
        public bool Restart = false;
        public string RestartExe = "";
        public string FromVersion = "";
        public string Result = "";
        public string Latest = "";
        public string Kind = "";
    }

    internal sealed class TargetFile
    {
        public string Source = "";
        public string Target = "";
        public string Rel = "";
        public string Backup = "";
        public bool Existed = false;
    }

    internal static class Program
    {
        private static readonly UTF8Encoding Utf8NoBom = new UTF8Encoding(false);

        private static int Main(string[] args)
        {
            try
            {
                if (args.Length >= 2 && args[0] == "--launch") return Launch(args[1]);
                if (args.Length >= 2 && args[0] == "--run") return Run(args[1]);
                return 2;
            }
            catch
            {
                return 1;
            }
        }

        // --launch 由启动器以隐藏的 winexe 方式拉起；它通过 WMI 创建真正执行替换的第二个进程，
        // 这样替换进程不在启动器的 Job 里，启动器退出时不会被一起结束。
        private static int Launch(string jobPath)
        {
            string exe = Process.GetCurrentProcess().MainModule.FileName;
            string cmd = Quote(exe) + " --run " + Quote(Path.GetFullPath(jobPath));
            try
            {
                using (ManagementClass mc = new ManagementClass("Win32_Process"))
                {
                    ManagementBaseObject inParams = mc.GetMethodParameters("Create");
                    inParams["CommandLine"] = cmd;
                    ManagementBaseObject outParams = mc.InvokeMethod("Create", inParams, null);
                    uint ret = Convert.ToUInt32(outParams["ReturnValue"]);
                    if (ret != 0) return 1;
                    return 0;
                }
            }
            catch (Exception ex)
            {
                try
                {
                    UpdateJob j = ReadJob(jobPath);
                    SafeLog(j.Log, "launcher failed: " + ex.Message);
                }
                catch { }
                return 1;
            }
        }

        private static int Run(string jobPath)
        {
            UpdateJob job = null;
            List<TargetFile> targets = new List<TargetFile>();
            string backupRoot = "";
            bool applied = false;
            try
            {
                job = ReadJob(jobPath);
                string root = FullDir(job.Root);
                string stage = FullDirNoSlash(job.Stage);
                SafeLog(job.Log, "start from=" + job.FromVersion + " to=" + job.Latest + " kind=" + job.Kind);

                if (job.WaitPid > 0)
                {
                    DateTime deadline = DateTime.UtcNow.AddSeconds(120);
                    while (DateTime.UtcNow < deadline && IsRunning(job.WaitPid)) Thread.Sleep(500);
                    if (IsRunning(job.WaitPid)) throw new Exception("old process is still running");
                }
                Thread.Sleep(400);

                string osl = Path.Combine(stage, "OSL");
                if (!Directory.Exists(osl)) throw new Exception("stage has no OSL directory");

                List<string> sources = new List<string>();
                sources.AddRange(Directory.GetFiles(osl, "*", SearchOption.AllDirectories));
                foreach (string f in Directory.GetFiles(stage, "*", SearchOption.TopDirectoryOnly))
                {
                    string ext = Path.GetExtension(f).ToLowerInvariant();
                    if (ext == ".exe" || ext == ".txt") sources.Add(f);
                }

                string rootPrefix = root.EndsWith("\\") ? root : root + "\\";
                foreach (string src in sources)
                {
                    if (!src.StartsWith(stage + "\\", StringComparison.OrdinalIgnoreCase)) continue;
                    string rel = src.Substring(stage.Length).TrimStart('\\', '/');
                    string dir = Path.GetDirectoryName(src);
                    bool underOsl = rel.StartsWith("OSL\\", StringComparison.OrdinalIgnoreCase) || rel.StartsWith("OSL/", StringComparison.OrdinalIgnoreCase);
                    bool atRoot = string.Equals(dir.TrimEnd('\\'), stage, StringComparison.OrdinalIgnoreCase);
                    if (!underOsl && !atRoot) continue;
                    string target = Path.GetFullPath(Path.Combine(rootPrefix, rel));
                    if (!target.StartsWith(rootPrefix, StringComparison.OrdinalIgnoreCase)) continue;
                    TargetFile t = new TargetFile();
                    t.Source = src;
                    t.Target = target;
                    t.Rel = rel;
                    t.Existed = File.Exists(target);
                    targets.Add(t);
                }
                if (targets.Count == 0) throw new Exception("stage has no files to apply");

                string stamp = DateTime.Now.ToString("yyyyMMdd-HHmmss");
                backupRoot = Path.Combine(root, "日志", "更新备份", stamp);
                int suffix = 2;
                while (Directory.Exists(backupRoot))
                {
                    backupRoot = Path.Combine(root, "日志", "更新备份", stamp + "-" + suffix);
                    suffix++;
                }

                // 先备份所有会被替换的旧文件；备份失败时不改任何目标。
                foreach (TargetFile t in targets)
                {
                    if (!t.Existed) continue;
                    string b = Path.Combine(backupRoot, t.Rel);
                    string bd = Path.GetDirectoryName(b);
                    if (!string.IsNullOrEmpty(bd)) Directory.CreateDirectory(bd);
                    File.Copy(t.Target, b, true);
                    t.Backup = b;
                }

                foreach (TargetFile t in targets)
                {
                    string td = Path.GetDirectoryName(t.Target);
                    if (!string.IsNullOrEmpty(td)) Directory.CreateDirectory(td);
                    File.Copy(t.Source, t.Target, true);
                    if (new FileInfo(t.Source).Length != new FileInfo(t.Target).Length)
                        throw new Exception("size mismatch: " + t.Rel);
                }
                applied = true;

                if (!string.IsNullOrEmpty(job.Latest))
                {
                    try
                    {
                        string logFile = Path.Combine(root, "更新日志-" + job.Latest + ".txt");
                        if (!File.Exists(logFile))
                            logFile = Path.Combine(root, "日志", "旧更新日志", "更新日志-" + job.Latest + ".txt");
                        string at = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ");
                        string json = "{\"schema\":1,\"from\":\"" + Json(job.FromVersion)
                            + "\",\"to\":\"" + Json(job.Latest)
                            + "\",\"kind\":\"" + Json(job.Kind)
                            + "\",\"at\":\"" + Json(at)
                            + "\",\"changelog\":\"" + Json(logFile) + "\"}";
                        if (!string.IsNullOrEmpty(job.Result))
                        {
                            string rd = Path.GetDirectoryName(job.Result);
                            if (!string.IsNullOrEmpty(rd)) Directory.CreateDirectory(rd);
                            File.WriteAllText(job.Result, json, Utf8NoBom);
                        }
                    }
                    catch (Exception ex) { SafeLog(job.Log, "result write failed: " + ex.Message); }
                }

                try { if (!string.IsNullOrEmpty(job.Pending)) File.Delete(job.Pending); } catch { }
                SafeLog(job.Log, "applied " + targets.Count + " files");

                try
                {
                    string parent = Path.Combine(root, "日志", "更新备份");
                    if (Directory.Exists(parent))
                    {
                        string[] dirs = Directory.GetDirectories(parent);
                        Array.Sort(dirs, StringComparer.OrdinalIgnoreCase);
                        for (int i = 0; i < dirs.Length - 1; i++)
                        {
                            try { Directory.Delete(dirs[i], true); } catch { }
                        }
                    }
                }
                catch { }

                try { if (Directory.Exists(stage)) Directory.Delete(stage, true); } catch { }

                if (job.Restart)
                {
                    string exe = job.RestartExe;
                    if (string.IsNullOrEmpty(exe) || !File.Exists(exe)) exe = Path.Combine(root, "OpenSpace Launcher 开放空间.exe");
                    if (!File.Exists(exe)) exe = Path.Combine(root, "OSL", "OSL.exe");
                    if (File.Exists(exe))
                    {
                        ProcessStartInfo psi = new ProcessStartInfo(exe);
                        psi.WorkingDirectory = root;
                        psi.UseShellExecute = true;
                        Process.Start(psi);
                    }
                    else SafeLog(job.Log, "restart exe not found");
                }
                return 0;
            }
            catch (Exception ex)
            {
                if (job != null) SafeLog(job.Log, "FAILED " + ex.Message);
                if (!applied)
                {
                    foreach (TargetFile t in targets)
                    {
                        try
                        {
                            if (!string.IsNullOrEmpty(t.Backup) && File.Exists(t.Backup)) File.Copy(t.Backup, t.Target, true);
                            else if (!t.Existed && File.Exists(t.Target)) File.Delete(t.Target);
                        }
                        catch { }
                    }
                    if (job != null)
                    {
                        try { if (!string.IsNullOrEmpty(job.Pending)) File.Delete(job.Pending); } catch { }
                    }
                }
                return 1;
            }
        }

        private static UpdateJob ReadJob(string path)
        {
            string[] lines = File.ReadAllLines(path, Utf8NoBom);
            if (lines.Length < 9) throw new Exception("job file is invalid");
            UpdateJob j = new UpdateJob();
            j.Root = lines[0];
            j.Stage = lines[1];
            j.Pending = lines[2];
            j.Log = lines[3];
            int pid;
            int.TryParse(lines[4], out pid);
            j.WaitPid = pid;
            j.Restart = lines[5] == "1";
            j.RestartExe = lines[6];
            j.FromVersion = lines[7];
            j.Result = lines[8];
            j.Latest = lines.Length > 9 ? lines[9] : "";
            j.Kind = lines.Length > 10 ? lines[10] : "";
            if (string.IsNullOrEmpty(j.Root) || string.IsNullOrEmpty(j.Stage)) throw new Exception("job file is incomplete");
            return j;
        }

        private static string FullDir(string p)
        {
            string full = Path.GetFullPath(p);
            return full.EndsWith("\\") ? full : full + "\\";
        }

        private static string FullDirNoSlash(string p)
        {
            string full = Path.GetFullPath(p);
            return full.TrimEnd('\\');
        }

        private static bool IsRunning(int pid)
        {
            try
            {
                Process p = Process.GetProcessById(pid);
                return !p.HasExited;
            }
            catch (ArgumentException) { return false; }
            catch { return false; }
        }

        private static void SafeLog(string path, string message)
        {
            try
            {
                if (string.IsNullOrEmpty(path)) return;
                string dir = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                File.AppendAllText(path, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " " + message + "\r\n", Utf8NoBom);
            }
            catch { }
        }

        private static string Quote(string s)
        {
            return "\"" + s + "\"";
        }

        private static string Json(string s)
        {
            if (s == null) return "";
            StringBuilder sb = new StringBuilder();
            foreach (char c in s)
            {
                if (c == '\\') sb.Append("\\\\");
                else if (c == '\"') sb.Append("\\\"");
                else if (c == '\r') sb.Append("\\r");
                else if (c == '\n') sb.Append("\\n");
                else if (c == '\t') sb.Append("\\t");
                else if (c < ' ') sb.Append("\\u" + ((int)c).ToString("x4"));
                else sb.Append(c);
            }
            return sb.ToString();
        }
    }
}
