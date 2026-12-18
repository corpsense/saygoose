using System;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Diagnostics;
using System.Windows.Forms;
using System.Drawing;
using System.Threading.Tasks;

class Installer
{
    static readonly string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static string root = Path.Combine(local, "Programs", "FlowVoice");
    static string data = Path.Combine(local, "FlowVoice");
    const string PythonUrl = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip";
    const string Digest = "4ACBED6DD1C744B0376E3B1CF57CE906F9DC9E95E68824584C8099A63025A3C3";

    static bool russian;
    static string T(string en, string ru) { return russian ? ru : en; }

    static void Prepare(string stage, bool gpu, Action<string> status) {
        using (var stream = typeof(Installer).Assembly.GetManifestResourceStream("payload"))
        using (var zip = new ZipArchive(stream, ZipArchiveMode.Read)) zip.ExtractToDirectory(stage);
        status(T("Downloading Python 3.12 for Windows…", "Загружаем Python 3.12 для Windows…"));
        string runtime = Path.Combine(stage, ".tools", "py");
        string archive = Path.Combine(stage, "python.zip");
        System.Net.ServicePointManager.SecurityProtocol = System.Net.SecurityProtocolType.Tls12;
        using (var client = new System.Net.WebClient()) client.DownloadFile(PythonUrl, archive);
        using (var hash = SHA256.Create())
        using (var input = File.OpenRead(archive)) {
            if (BitConverter.ToString(hash.ComputeHash(input)).Replace("-", "") != Digest)
                throw new InvalidDataException(T("Python download failed checksum verification.", "Контрольная сумма Python не совпала."));
        }
        ZipFile.ExtractToDirectory(archive, runtime);
        File.Delete(archive);
        Directory.CreateDirectory(Path.Combine(runtime, "Lib", "site-packages"));
        File.WriteAllLines(Path.Combine(runtime, "python312._pth"),
            new [] {"python312.zip", ".", @"Lib\site-packages", @"..\..\", "import site"});
        var info = new ProcessStartInfo(Path.Combine(runtime, "python.exe"),
            "-B -X utf8 bootstrap.py" + (gpu ? " --gpu" : "")) {
            WorkingDirectory = stage, CreateNoWindow = true, UseShellExecute = false,
            RedirectStandardOutput = true, RedirectStandardError = true,
            StandardOutputEncoding = System.Text.Encoding.UTF8,
            StandardErrorEncoding = System.Text.Encoding.UTF8
        };
        info.EnvironmentVariables["FLOW_HOME"] = data;
        info.EnvironmentVariables["FLOW_SETUP_LANGUAGE"] = russian ? "ru" : "en";
        info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        status(T("Downloading Flow components…", "Загружаем компоненты Flow…"));
        using (var child = Process.Start(info)) {
            var errors = child.StandardError.ReadToEndAsync();
            string line;
            while ((line = child.StandardOutput.ReadLine()) != null) status(line);
            child.WaitForExit();
            if (child.ExitCode != 0) {
                string message = errors.Result.Trim();
                throw new IOException(T("Could not install Flow. Check your connection and try again.\n", "Не удалось подготовить Flow. Проверьте подключение и повторите установку.\n") +
                    message.Substring(Math.Max(0, message.Length - 500)));
            }
        }
        File.Delete(Path.Combine(stage, "bootstrap.py"));
        File.Delete(Path.Combine(stage, "runtime_layout.py"));
        File.Delete(Path.Combine(stage, "wheels.json"));
    }

    static void CleanWorkspace(string directory, string parent, string prefix) {
        string path = Path.GetFullPath(directory);
        string name = Path.GetFileName(path);
        Guid id;
        if (String.Equals(Path.GetDirectoryName(path), Path.GetFullPath(parent).TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)
            && name.StartsWith(prefix) && Guid.TryParseExact(name.Substring(prefix.Length), "N", out id)
            && Directory.Exists(path) && (File.GetAttributes(path) & FileAttributes.ReparsePoint) == 0)
            Directory.Delete(path, true);
    }

    static void Install(bool test, bool gpu, Action<string> status) {
        string stage = root + "-" + Guid.NewGuid().ToString("N");
        string previous = stage + "-previous";
        Directory.CreateDirectory(stage);
        try {
            Prepare(stage, gpu, status);
            if (russian) File.WriteAllText(Path.Combine(stage, "setup-ru"), "");
            Maintenance.Prepare(stage);
            if (Directory.Exists(root)) {
                if (!File.Exists(Path.Combine(root, "Flow.exe")) || File.Exists(Path.Combine(data, "flow.lock")))
                    throw new IOException(T("The Flow folder is in use. Quit Flow and try again.", "Папка FlowVoice занята. Закройте Flow и повторите установку."));
                Directory.Move(root, previous);
            }
            try { Directory.Move(stage, root); }
            catch {
                if (!Directory.Exists(root) && Directory.Exists(previous)) Directory.Move(previous, root);
                throw;
            }
        } finally {
            CleanWorkspace(stage, Path.GetDirectoryName(root), Path.GetFileName(root) + "-");
        }
        if(test)return;
        Maintenance.Register();
        using(var key=Microsoft.Win32.Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run",true)){
            if(key!=null && key.GetValue("FlowVoice")!=null)
                key.SetValue("FlowVoice","\""+Path.Combine(root,"Flow.exe")+"\" --tray");
        }
        status(T("Adding Flow to the Start menu…", "Добавляем ярлык в меню «Пуск»…"));
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic shortcut=shell.CreateShortcut(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"Flow.lnk"));
        shortcut.TargetPath=Path.Combine(root,"Flow.exe");
        shortcut.WorkingDirectory=root;
        shortcut.Save();
    }
    // WinGet installs the default CPU build for this user without opening Flow.
    static int InstallSilent(bool verify) {
        try {
            if (File.Exists(Path.Combine(data, "flow.lock"))) return 1618;
            Install(verify, false, Console.WriteLine);
            return 0;
        } catch (Exception ex) {
            Console.Error.WriteLine(ex.Message);
            return 1;
        }
    }

    [STAThread]
    static int Main(string[] args) {
        bool silent = args.Length == 1 && args[0] == "--silent";
        bool verifyGpu = args.Length == 2 && args[0] == "--verify-gpu";
        if (verifyGpu || (args.Length == 1 && args[0] == "--verify")) {
            string folder = Path.Combine(Path.GetTempPath(), "Flow-" + Guid.NewGuid().ToString("N"));
            root = Path.Combine(folder, "app");
            data = Path.Combine(folder, "data");
            Directory.CreateDirectory(folder);
            try {
                if (verifyGpu) {
                    var model = Path.Combine(data, "models", "tiny");
                    Directory.CreateDirectory(model);
                    foreach (string file in new[] {"config.json", "model.bin", "tokenizer.json",
                                                     "vocabulary.txt", "vocabulary.json", "preprocessor_config.json"}) {
                        string source = Path.Combine(args[1], file);
                        if (File.Exists(source)) File.Copy(source, Path.Combine(model, file));
                    }
                }
                if (verifyGpu) Install(true, true, Console.WriteLine);
                else if (InstallSilent(true) != 0) return 2;
                var site = Path.Combine(root, ".tools", "py", "Lib", "site-packages");
                var qt = Path.Combine(site, "PySide6");
                if (Directory.Exists(Path.Combine(site, "pip")) || Directory.Exists(Path.Combine(qt, "qml"))
                    || !File.Exists(Path.Combine(qt, "plugins", "platforms", "qwindows.dll")))
                    throw new InvalidDataException("Unexpected runtime layout");
                long bytes = 0;
                foreach (string file in Directory.EnumerateFiles(root, "*", SearchOption.AllDirectories))
                    bytes += new FileInfo(file).Length;
                Console.WriteLine("Installed bytes before first launch (without models): " + bytes);
                var check = new ProcessStartInfo(Path.Combine(root, "Flow.exe"), "--verify");
                check.UseShellExecute = false;
                check.EnvironmentVariables["FLOW_HOME"] = data;
                using (var child = Process.Start(check)) {
                    child.WaitForExit();
                    if (child.ExitCode != 0) return child.ExitCode;
                    string result = File.ReadAllText(Path.Combine(data, "verified.txt"));
                    Console.WriteLine(result);
                    if (!result.Contains("\"tiny\"")) return 5;
                    if (verifyGpu && !result.Contains("\"tiny\": \"CUDA\"")) return 3;
                    Maintenance.RemoveFiles(root, data, false);
                    if (File.Exists(Path.Combine(root,"Flow.exe")) || !File.Exists(Path.Combine(data,"flow.sqlite")))
                        return 4;
                    Console.WriteLine("Uninstall kept local data.");
                    return 0;
                }
            } catch (Exception ex) { Console.Error.WriteLine(ex); return 2; }
            finally {
                try { CleanWorkspace(folder, Path.GetTempPath(), "Flow-"); } catch (IOException) {}
            }
        }
        if (args.Length != 0 && !silent) return 87;
        bool owner;
        using (var guard = new System.Threading.Mutex(true, @"Local\FlowVoiceWebSetup", out owner)) {
            if (!owner) {
                if (silent) return 1618;
                MessageBox.Show("Flow Setup is already running.", "Flow");
                return 1;
            }
            try { return silent ? InstallSilent(false) : ShowInstaller(); }
            finally { guard.ReleaseMutex(); }
        }
    }

    static int ShowInstaller() {
        Application.EnableVisualStyles();
        var form=new Form{Text="Flow",ClientSize=new Size(500,216),StartPosition=FormStartPosition.CenterScreen,
            FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,Font=new Font("Segoe UI",10)};
        form.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        var heading=new Label{Location=new Point(24,22),AutoSize=true,Font=new Font("Segoe UI",15,FontStyle.Bold)};
        var language=new ComboBox{Location=new Point(334,25),Width=140,
            DropDownStyle=ComboBoxStyle.DropDownList,AccessibleName="Language"};
        language.Items.AddRange(new object[]{"English","Русский"});
        var info=new Label{Location=new Point(24,65),Size=new Size(452,56)};
        var button=new Button{Location=new Point(334,160),Size=new Size(140,36)};
        var gpu=new CheckBox{Location=new Point(24,122),AutoSize=true};
        language.SelectedIndexChanged+=(s,e)=>{
            russian=language.SelectedIndex==1;
            heading.Text=T("Install Flow", "Установка Flow");
            info.Text=T("Setup downloads Whisper Tiny for offline dictation. Quit Flow from the system tray before reinstalling.",
                        "Для диктовки без интернета загрузится Whisper Tiny. Перед переустановкой выйдите из Flow через значок в трее.");
            gpu.Text=T("Add CUDA for NVIDIA GPUs (about 1.5 GB)",
                       "Добавить CUDA для видеокарт NVIDIA (около 1,5 ГБ)");
            button.Text=T("Install", "Установить");
        };
        language.SelectedIndex=0;
        form.Controls.AddRange(new Control[]{heading,language,info,gpu,button});
        bool ready=false;
        form.FormClosing+=(s,e)=>{if(!button.Enabled)e.Cancel=true;};
        button.Click+=async(s,e)=>{
            if(ready){Process.Start(Path.Combine(root,"Flow.exe"));form.Close();return;}
            button.Enabled=false;
            bool cuda=gpu.Checked;
            gpu.Enabled=false;
            language.Enabled=false;
            try {
                if(File.Exists(Path.Combine(local,"FlowVoice","flow.lock")))
                    throw new IOException(T("Quit Flow from the system tray before installing.", "Сначала выйдите из Flow через значок в трее."));
                await Task.Run(()=>Install(false,cuda,msg=>form.BeginInvoke((Action)(()=>info.Text=msg))));
                heading.Text=T("Flow is ready", "Flow установлен");
                info.Text=T("Open Flow now or find it in the Start menu.", "Приложение доступно через меню «Пуск».");
                button.Text=T("Open Flow", "Запустить");
                ready=true;
            } catch(Exception err){MessageBox.Show(err.Message,"Flow");}
            finally{button.Enabled=true;gpu.Enabled=!ready;language.Enabled=!ready;}
        };
        Application.Run(form);
        return 0;
    }
}
