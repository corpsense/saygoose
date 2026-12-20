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
    static bool fast;
    static bool applyMode;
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
        info.EnvironmentVariables["FLOW_SETUP_MODE"] = fast ? "fast" : "quality";
        info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        status(T("Downloading SayGoose components…", "Загружаем компоненты SayGoose…"));
        using (var child = Process.Start(info)) {
            var errors = child.StandardError.ReadToEndAsync();
            string line;
            while ((line = child.StandardOutput.ReadLine()) != null) status(line);
            child.WaitForExit();
            if (child.ExitCode != 0) {
                string message = errors.Result.Trim();
                if (message.Contains("SHA-256") || message.Contains("checksum"))
                    throw new IOException(T(
                        "A downloaded file failed verification. Restart setup. If this happens again, stop and report it.",
                        "Файл не прошёл проверку. Перезапустите установку. Если ошибка повторится, сообщите о ней."));
                if (message.Contains("No space left") || message.Contains("WinError 112"))
                    throw new IOException(T("Free up disk space and try again.",
                                            "Освободите место на диске и повторите установку."));
                // The pinned ONNX runtime contains a 118-character relative path.
                if (message.Contains("WinError 206") || message.Contains("path too long") ||
                    (runtime.Length + 1 + 118 >= 260 && message.Contains("CalledProcessError")))
                    throw new IOException(T(
                        "Setup could not unpack components. The folder path may be too long. Try a shorter local path.",
                        "Не удалось распаковать компоненты. Возможно, путь слишком длинный. Попробуйте более короткий локальный путь."));
                if (message.Contains("CalledProcessError"))
                    throw new IOException(T(
                        "Component setup failed. Check free disk space and write access, then try again.",
                        "Не удалось установить компоненты. Проверьте место на диске и доступ к папке, затем повторите попытку."));
                throw new IOException(T(
                    "Could not prepare SayGoose. Check network access and free disk space, then try again.",
                    "Не удалось подготовить SayGoose. Проверьте подключение и место на диске, затем повторите попытку."));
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
        string stage = test ? Path.Combine(Path.GetDirectoryName(root), "stage")
                            : root + "-" + Guid.NewGuid().ToString("N");
        if (Directory.Exists(stage)) throw new IOException(T(
            "Temporary folder is busy. Restart setup.",
            "Временная папка занята. Перезапустите установку."));
        string previous = stage + "-previous";
        Directory.CreateDirectory(stage);
        try {
            Prepare(stage, gpu, status);
            if (russian) File.WriteAllText(Path.Combine(stage, "setup-ru"), "");
            File.WriteAllText(Path.Combine(stage, "setup-mode"), (fast ? "fast:" : "quality:") +
                Guid.NewGuid().ToString("N") + (applyMode ? ":apply" : ":new"));
            Maintenance.Prepare(stage);
            if (Directory.Exists(root)) {
                if (!File.Exists(Path.Combine(root, "Flow.exe")) || File.Exists(Path.Combine(data, "flow.lock")))
                    throw new IOException(T("The SayGoose folder is in use. Quit SayGoose and try again.", "Папка приложения занята. Закройте SayGoose и повторите установку."));
                Directory.Move(root, previous);
            }
            try { Directory.Move(stage, root); }
            catch {
                if (!Directory.Exists(root) && Directory.Exists(previous)) Directory.Move(previous, root);
                throw;
            }
        } finally {
            if (!test) CleanWorkspace(stage, Path.GetDirectoryName(root), Path.GetFileName(root) + "-");
        }
        if(test)return;
        Maintenance.Register();
        using(var key=Microsoft.Win32.Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run",true)){
            if(key!=null && key.GetValue("FlowVoice")!=null)
                key.SetValue("FlowVoice","\""+Path.Combine(root,"Flow.exe")+"\" --tray");
        }
        status(T("Adding SayGoose to the Start menu…", "Добавляем ярлык в меню «Пуск»…"));
        Maintenance.MenuShortcut();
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
        fast = verifyGpu || (args.Length == 1 && args[0] == "--verify-fast");
        if (fast || (args.Length == 1 && args[0] == "--verify")) {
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
                    if (!result.Contains(fast ? "\"tiny\"" : "\"turbo\"")) return 5;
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
                MessageBox.Show("SayGoose Setup is already running.", "SayGoose");
                return 1;
            }
            try { return silent ? InstallSilent(false) : ShowInstaller(); }
            finally { guard.ReleaseMutex(); }
        }
    }

    static int ShowInstaller() {
        Application.EnableVisualStyles();
        var form=new Form{Text="SayGoose",ClientSize=new Size(540,422),StartPosition=FormStartPosition.CenterScreen,
            FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,Font=new Font("Segoe UI",10)};
        form.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Maintenance.Brand(form);
        var heading=new Label{Location=new Point(72,18),AutoSize=true,Font=new Font("Segoe UI",15,FontStyle.Bold)};
        var language=new ComboBox{Location=new Point(376,21),Width=140,
            DropDownStyle=ComboBoxStyle.DropDownList,AccessibleName="Language"};
        language.Items.AddRange(new object[]{"English","Русский"});
        var bold=new Font(form.Font,FontStyle.Bold);
        var mixed=new RadioButton{Location=new Point(24,66),AutoSize=true,Font=bold,Checked=true};
        var detail=new Label{Location=new Point(43,92),Size=new Size(474,42)};
        var light=new RadioButton{Location=new Point(24,138),AutoSize=true,Font=bold};
        var speed=new Label{Location=new Point(43,164),Size=new Size(474,42)};
        var gpu=new CheckBox{Location=new Point(24,213),AutoSize=true,Font=bold};
        var help=new Label{Location=new Point(43,239),Size=new Size(474,61)};
        var apply=new CheckBox{Location=new Point(24,303),AutoSize=true,
            Visible=File.Exists(Path.Combine(data,"flow.sqlite"))};
        var info=new Label{Location=new Point(24,345),Size=new Size(332,66)};
        var button=new Button{Location=new Point(360,352),Size=new Size(156,38)};
        Action refresh=()=>{
            russian=language.SelectedIndex==1;
            heading.Text=T("Install SayGoose", "Установка SayGoose");
            mixed.Text=T("High accuracy  ·  Recommended", "Высокая точность  ·  Рекомендуем");
            detail.Text=T("Whisper Turbo for mixed languages, names and technical terms. Works offline. Recognition can take longer on a CPU.",
                          "Whisper Turbo для смешанной речи, имён и терминов. Работает без интернета. На CPU распознавание может занять больше времени.");
            light.Text=T("Fast  ·  Smaller download", "Быстрый режим  ·  Меньше загрузка");
            speed.Text=T("Whisper Tiny for older PCs. Works offline but may miss more words, especially when switching languages.",
                         "Whisper Tiny для слабых ПК. Работает без интернета, но чаще ошибается при смене языка.");
            gpu.Text=T("NVIDIA acceleration (CUDA)  ·  Optional, +1.5 GB",
                       "Ускорение NVIDIA (CUDA)  ·  По желанию, +1,5 ГБ");
            help.Text=T("Uses a compatible NVIDIA graphics card to speed up recognition. It doesn’t improve accuracy. Leave off for Intel, AMD or if unsure.",
                        "Ускоряет распознавание на совместимых видеокартах NVIDIA. На точность не влияет. Для Intel, AMD или если сомневаетесь, оставьте выключенным.");
            apply.Text=T("Apply this mode to my existing dictation settings",
                         "Применить режим к текущим настройкам диктовки");
            string size=light.Checked ? T("283 MB","283 МБ") : T("1.83 GB","1,83 ГБ");
            info.Text=T("Download: about "+size+(gpu.Checked ? " + 1.5 GB" : "")+"\nBoth modes detect languages automatically.",
                        "Загрузка: около "+size+(gpu.Checked ? " + 1,5 ГБ" : "")+"\nОба режима определяют язык автоматически.");
            button.Text=T("Install", "Установить");
        };
        language.SelectedIndexChanged+=(s,e)=>refresh();
        light.CheckedChanged+=(s,e)=>refresh();
        gpu.CheckedChanged+=(s,e)=>refresh();
        language.SelectedIndex=0;
        form.Controls.AddRange(new Control[]{heading,language,mixed,detail,light,speed,gpu,help,apply,info,button});
        Maintenance.Primary(button);
        bool ready=false;
        form.FormClosing+=(s,e)=>{if(!button.Enabled)e.Cancel=true;};
        button.Click+=async(s,e)=>{
            if(ready){Process.Start(Path.Combine(root,"Flow.exe"));form.Close();return;}
            button.Enabled=false;
            bool cuda=gpu.Checked;
            fast=light.Checked;
            applyMode=apply.Visible && apply.Checked;
            gpu.Enabled=language.Enabled=light.Enabled=mixed.Enabled=apply.Enabled=false;
            try {
                if(File.Exists(Path.Combine(data,"flow.lock")))
                    throw new IOException(T("Quit SayGoose from the system tray before installing.", "Сначала выйдите из SayGoose через значок в трее."));
                await Task.Run(()=>Install(false,cuda,msg=>form.BeginInvoke((Action)(()=>info.Text=msg))));
                heading.Text=T("SayGoose is ready", "SayGoose установлен");
                info.Text=T("Open SayGoose now or find it in the Start menu.", "Приложение доступно через меню «Пуск».");
                button.Text=T("Open SayGoose", "Запустить");
                ready=true;
            } catch(Exception err){MessageBox.Show(err.Message,"SayGoose");refresh();}
            finally{button.Enabled=true;gpu.Enabled=language.Enabled=light.Enabled=mixed.Enabled=apply.Enabled=!ready;}
        };
        Application.Run(form);
        return 0;
    }
}
