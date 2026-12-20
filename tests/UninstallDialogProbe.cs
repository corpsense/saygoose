// Run the shipping uninstall helper and its real WinForms confirmation in a
// disposable Windows VM. No coordinates, foreground desktop or keyboard input.
using System;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

internal static class UninstallDialogProbe {
    [STAThread]
    static int Main(string[] args) {
        if (Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT") != "github-hosted" ||
            Environment.GetEnvironmentVariable("GITHUB_ACTIONS") != "true" ||
            Environment.GetEnvironmentVariable("GITHUB_REPOSITORY") != "corpsense/whisper_local" ||
            args.Length != 1) return 2;

        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string launcher = Path.Combine(local, "Programs", "FlowVoice", "Flow.exe");
        string profile = Path.Combine(local, "FlowVoice", "flow.sqlite");
        if (!File.Exists(launcher) || !File.Exists(profile)) return 3;
        var assembly = Assembly.LoadFile(Path.GetFullPath(args[0]));
        var clock = new Timer { Interval = 200 };
        var deadline = DateTime.UtcNow.AddSeconds(90);
        bool clicked = false;
        clock.Tick += delegate {
            if (DateTime.UtcNow > deadline) {
                Console.Error.WriteLine("Timeout: confirmation clicked = " + clicked);
                Environment.Exit(4);
            }
            if (clicked) {
                // A final informational MessageBox runs a nested message loop.
                // Its text carries no decision. Verify the effects before exiting the test host.
                using (var key = Registry.CurrentUser.OpenSubKey(
                    @"Software\Microsoft\Windows\CurrentVersion\Uninstall\FlowVoice")) {
                    if (key == null && !File.Exists(launcher) && File.Exists(profile)) {
                        Console.WriteLine("PASS removal via the shipping helper with data retained");
                        Environment.Exit(0);
                    }
                }
                return;
            }
            foreach (Form dialog in Application.OpenForms) {
                if (dialog.Text != "Uninstall SayGoose" || !dialog.Visible) continue;
                Button confirm = null;
                CheckBox erase = null;
                foreach (Control control in dialog.Controls) {
                    if (control is CheckBox) erase = (CheckBox)control;
                    if (control is Button && control.Text == "Uninstall SayGoose")
                        confirm = (Button)control;
                }
                if (confirm == null || !confirm.Enabled || erase == null || erase.Checked ||
                    dialog.AcceptButton != dialog.CancelButton) Environment.Exit(5);
                clicked = true;
                Console.WriteLine("PASS default action is Cancel, delete data is unchecked");
                confirm.PerformClick();
                return;
            }
        };
        clock.Start();
        // This is the same entry point and argument launched by --uninstall.
        object result = assembly.EntryPoint.Invoke(null, new object[] {new[] {"--remove-flow"}});
        clock.Stop();
        return clicked && (int)result == 0 ? 0 : 6;
    }
}
