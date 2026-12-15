﻿using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("OpenSpace Launcher 开放空间")]
[assembly: AssemblyProduct("OSL 开放空间")]
[assembly: AssemblyDescription("开放空间 单机启动器")]
[assembly: AssemblyCopyright("星晞")]

static class Program
{
    [STAThread]
    static int Main(string[] args)
    {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string inner = Path.Combine(dir, "OSL", "OSL.exe");
        if (!File.Exists(inner))
        {
            MessageBox.Show(
                "找不到 OSL\\OSL.exe。\r\n\r\n请把压缩包里的整个文件夹一起解压，不要只拿出这一个 exe。",
                "OpenSpace Launcher 开放空间", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 2;
        }

        try
        {
            var psi = new ProcessStartInfo(inner)
            {
                WorkingDirectory = Path.GetDirectoryName(inner),
                UseShellExecute = false
            };
            foreach (string a in args) psi.Arguments += (psi.Arguments.Length > 0 ? " " : "") + a;
            // 有些开发环境会把 ELECTRON_RUN_AS_NODE 带进子进程，那会让 Electron 变成纯 node、窗口一闪不出
            psi.EnvironmentVariables.Remove("ELECTRON_RUN_AS_NODE");
            psi.EnvironmentVariables.Remove("ELECTRON_NO_ATTACH_CONSOLE");
            Process.Start(psi);
            return 0;
        }
        catch (Exception ex)
        {
            MessageBox.Show("启动失败：" + ex.Message, "OpenSpace Launcher 开放空间",
                MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
