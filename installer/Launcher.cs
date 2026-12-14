using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;

class Launcher
{
    [STAThread]
    static int Main(string[] args)
    {
        try {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string python = Path.Combine(root, @".tools\py\pythonw.exe");
            bool test = Array.IndexOf(args, "--verify") >= 0;
            var start = new ProcessStartInfo(python, "\""+Path.Combine(root,"main.py")+"\"" +
                (test ? " --verify" : Array.IndexOf(args,"--tray")>=0 ? " --tray" : ""));
            start.UseShellExecute = false;
            start.WorkingDirectory = root;
            var process = Process.Start(start);
            if (!test) return 0;
            process.WaitForExit();
            return process.ExitCode;
        } catch(Exception e) {
            MessageBox.Show(e.Message,"Flow");
            return 1;
        }
    }
}
