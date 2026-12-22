using System;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Diagnostics;
using System.Windows.Forms;
using System.Drawing;
using System.Threading;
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

    static void DownloadPython(string archive, CancellationToken stop) {
        for (int attempt=1; ; attempt++) {
            stop.ThrowIfCancellationRequested();
            var request=(System.Net.HttpWebRequest)System.Net.WebRequest.Create(PythonUrl);
            request.Timeout=request.ReadWriteTimeout=40000;
            try {
                using (stop.Register(request.Abort))
                using (var response=request.GetResponse())
                using (var input=response.GetResponseStream())
                using (var output=File.Create(archive)) {
                    var buffer=new byte[65536];
                    for (;;) {
                        stop.ThrowIfCancellationRequested();
                        int count;
                        try { count=input.Read(buffer,0,buffer.Length); }
                        catch (IOException ex) { throw new System.Net.WebException("Interrupted transfer",ex); }
                        if (count==0) break;
                        output.Write(buffer,0,count);
                    }
                    if (response.ContentLength>=0 && output.Length!=response.ContentLength)
                        throw new System.Net.WebException("Incomplete transfer");
                }
                return;
            } catch (System.Net.WebException ex) {
                if (ex.Response!=null) ex.Response.Close();
                stop.ThrowIfCancellationRequested();
                if (attempt>=3 || ex.Status==System.Net.WebExceptionStatus.ProtocolError) throw;
                stop.WaitHandle.WaitOne(1000*attempt);
            } catch (ObjectDisposedException) {
                stop.ThrowIfCancellationRequested();
                throw;
            }
        }
    }

    static void Prepare(string stage, bool gpu, Action<string> status, CancellationToken stop) {
        stop.ThrowIfCancellationRequested();
        using (var stream = typeof(Installer).Assembly.GetManifestResourceStream("payload"))
        using (var zip = new ZipArchive(stream, ZipArchiveMode.Read)) zip.ExtractToDirectory(stage);
        status(T("Downloading Python 3.12 for Windows…", "Загружаем Python 3.12 для Windows…"));
        string runtime = Path.Combine(stage, ".tools", "py");
        string archive = Path.Combine(stage, "python.zip");
        System.Net.ServicePointManager.SecurityProtocol = System.Net.SecurityProtocolType.Tls12;
        DownloadPython(archive, stop);
        stop.ThrowIfCancellationRequested();
        using (var hash = SHA256.Create())
        using (var input = File.OpenRead(archive)) {
            if (BitConverter.ToString(hash.ComputeHash(input)).Replace("-", "") != Digest)
                throw new SetupError(T("Python download failed checksum verification.", "Контрольная сумма Python не совпала."));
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
        stop.ThrowIfCancellationRequested();
        status(T("Downloading SayGoose components…", "Загружаем компоненты SayGoose…"));
        // Let pip/model writes finish safely. Never terminate a process that may be committing files.
        using (var child = Process.Start(info))
        using (stop.Register(() => {
            try {
                using (File.Open(Path.Combine(stage,".setup-cancel"),FileMode.CreateNew,FileAccess.Write)) {}
            }
            catch (IOException) {}
            catch (UnauthorizedAccessException) {}
        })) {
            var errors = child.StandardError.ReadToEndAsync();
            string line;
            while ((line = child.StandardOutput.ReadLine()) != null) status(line);
            child.WaitForExit();
            stop.ThrowIfCancellationRequested();
            if (child.ExitCode != 0) {
                string message = errors.Result.Trim();
                if (message.Contains("SHA-256") || message.Contains("checksum") || message.Contains("Контрольная сумма"))
                    throw new SetupError(T(
                        "A downloaded file failed verification. Restart setup. If this happens again, stop and report it.",
                        "Файл не прошёл проверку. Перезапустите установку. Если ошибка повторится, сообщите о ней."));
                if (message.Contains("No space left") || message.Contains("WinError 112") || message.Contains("WinError 39") || message.Contains("Errno 28"))
                    throw new SetupError(T("Free up disk space and try again.",
                                            "Освободите место на диске и повторите установку."));
                // The pinned ONNX runtime contains a 118-character relative path.
                if (message.Contains("WinError 206") || message.Contains("path too long") ||
                    (runtime.Length + 1 + 118 >= 260 && message.Contains("CalledProcessError")))
                    throw new SetupError(T(
                        "Setup could not unpack components. The folder path may be too long. Try a shorter local path.",
                        "Не удалось распаковать компоненты. Возможно, путь слишком длинный. Попробуйте более короткий локальный путь."));
                if (message.Contains("CalledProcessError"))
                    throw new SetupError(T(
                        "Component setup failed. Check free disk space and write access, then try again.",
                        "Не удалось установить компоненты. Проверьте место на диске и доступ к папке, затем повторите попытку."));
                throw new SetupError(T(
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
        if (!String.Equals(Path.GetDirectoryName(path),Path.GetFullPath(parent).TrimEnd('\\'),StringComparison.OrdinalIgnoreCase)
            || !name.StartsWith(prefix,StringComparison.Ordinal) || !Directory.Exists(path)) return;
        string suffix=name.Substring(prefix.Length);
        bool ours=prefix==".sg-" ? System.Text.RegularExpressions.Regex.IsMatch(suffix,"^[a-f0-9]{12}$")
                                 : Guid.TryParseExact(suffix,"N",out id);
        if (ours) Maintenance.RemoveStage(path);
    }

    sealed class SetupError : IOException {
        internal SetupError(string message) : base(message) {}
    }

    static string Explain(Exception error) {
        if (error is SetupError) return error.Message;
        int code=error.HResult & 0xffff;
        if (error is PathTooLongException || code==206)
            return T("The Windows profile path is too long to unpack SayGoose. Use a shorter local profile path.",
                     "Путь к профилю Windows слишком длинный для распаковки SayGoose. Нужен более короткий путь к локальному профилю.");
        if (code==39 || code==112)
            return T("Free up disk space and try again.", "Освободите место на диске и повторите установку.");
        if (error is UnauthorizedAccessException || code==5 || code==32)
            return T("Close SayGoose and check write access to its folder.",
                     "Закройте SayGoose и проверьте доступ на запись в папку приложения.");
        if (error is InvalidDataException)
            return T("Setup could not verify the package or installation folder. Check the files before retrying.",
                     "Не удалось проверить пакет или папку установки. Проверьте файлы и повторите попытку.");
        if (error is System.Net.WebException)
            return T("Could not download Python. Check your connection and try again.",
                     "Не удалось загрузить Python. Проверьте подключение и повторите установку.");
        return T("Setup could not finish. Check free disk space and folder access, then try again.",
                 "Не удалось завершить установку. Проверьте место на диске и доступ к папке, затем повторите попытку.");
    }

    static SetupError RegistrationError() {
        return new SetupError(T("Setup could not verify the Windows uninstall entry. It was left unchanged.",
                                "Не удалось подтвердить, что запись удаления в Windows относится к SayGoose. Запись сохранена без изменений."));
    }

    static void CheckApp(string folder) {
        Maintenance.CheckPath(folder);
        foreach (var name in new[]{"Flow.exe","main.py"}) {
            string file=Path.Combine(folder,name);
            if (!File.Exists(file)) throw new SetupError(T(
                "The target folder contains an unrecognized installation. Setup stopped.",
                "Не удалось распознать установленное приложение в целевой папке. Установка остановлена."));
            Maintenance.CheckPath(file);
        }
    }

    static void CheckIdle() {
        if (Directory.Exists(data)) Maintenance.CheckPath(data);
        if (File.Exists(Path.Combine(data,"flow.lock")))
            throw new SetupError(T("Quit SayGoose from the system tray before installing.",
                                   "Сначала выйдите из SayGoose через значок в трее."));
    }

    // A restart may find the old app between the two directory moves. Match only the
    // recorded backup and the exact pre-swap files. Never pick a folder by age or a wildcard.
    static string Identity(string folder) {
        CheckApp(folder);
        bool indexed=File.Exists(Path.Combine(folder,"flow.files"));
        if (indexed) Maintenance.Inventory(folder);
        // Keep support for older layouts without an inventory. Require both application files.
        string[] names=indexed ? new[]{"Flow.exe","main.py","flow.files"}
                               : new[]{"Flow.exe","main.py","flow.ico","storage.py"};
        var proof=new System.Text.StringBuilder(indexed ? "index:" : "legacy:");
        using (var hash=SHA256.Create()) {
            foreach (string name in names) {
                string file=Path.Combine(folder,name);
                Maintenance.CheckPath(file);
                using (var input=File.OpenRead(file))
                    proof.Append(Convert.ToBase64String(hash.ComputeHash(input)));
            }
        }
        return proof.ToString();
    }

    static SetupError RecoveryError() {
        return new SetupError(T(
            "Setup cannot verify the interrupted installation. Keep the backup folder and contact support.",
            "Не удалось проверить прерванную установку. Сохраните резервную папку и обратитесь за помощью."));
    }

    static void Recover(string journal) {
        if (!File.Exists(journal)) return;
        Maintenance.CheckPath(journal);
        if (new FileInfo(journal).Length>256) throw RecoveryError();
        string[] lines=File.ReadAllLines(journal);
        Guid id;
        if (lines.Length!=3 || lines[0]!="SayGoose" || !Guid.TryParseExact(lines[1],"N",out id))
            throw RecoveryError();
        string previous=root+"-"+id.ToString("N")+"-previous";
        bool moved=Directory.Exists(previous);
        if ((!moved && !Directory.Exists(root)) || Identity(moved ? previous : root)!=lines[2])
            throw RecoveryError();
        if (!Directory.Exists(root)) Directory.Move(previous,root);
        else if (moved) CheckApp(root);
        File.Delete(journal);
    }

    static void Install(bool test, bool gpu, Action<string> status,
                        CancellationToken stop=default(CancellationToken), Action committing=null) {
        string parent=Path.GetDirectoryName(root);
        if (Directory.Exists(parent)) Maintenance.CheckPath(parent);
        CheckIdle();
        string journal=root+"-pending";
        if (!test) Recover(journal);
        if (!test && !Maintenance.CanRegister()) throw RegistrationError();
        string before=Directory.Exists(root) ? Identity(root) : null;
        // Keep the staging path short as the runtime has a 118-character relative path.
        string id=Guid.NewGuid().ToString("N");
        string stage=Path.Combine(parent,test ? "stage" : ".sg-"+id.Substring(0,12));
        string previous=root+"-"+id+"-previous";
        foreach (var folder in new[]{stage,root})
            if (Path.Combine(folder,".tools","py").Length+1+118>=260) throw new PathTooLongException();
        if (Directory.Exists(stage) || File.Exists(stage) || Directory.Exists(previous))
            throw new SetupError(T("Temporary folder is busy. Restart setup.",
                                   "Временная папка занята. Перезапустите установку."));
        stop.ThrowIfCancellationRequested();
        Directory.CreateDirectory(stage);
        bool committed=false;
        try {
            Prepare(stage, gpu, status, stop);
            stop.ThrowIfCancellationRequested();
            if (russian) File.WriteAllText(Path.Combine(stage, "setup-ru"), "");
            File.WriteAllText(Path.Combine(stage, "setup-mode"), (fast ? "fast:" : "quality:") +
                Guid.NewGuid().ToString("N") + (applyMode ? ":apply" : ":new"));
            Maintenance.Prepare(stage);
            if (committing!=null) committing();
            stop.ThrowIfCancellationRequested();
            CheckIdle();
            if (!test && !Maintenance.CanRegister()) throw RegistrationError();
            bool upgrade=before!=null;
            if (upgrade!=Directory.Exists(root) || (upgrade && Identity(root)!=before))
                throw new SetupError(T("The installation changed. Restart setup.",
                                       "Во время установки изменились файлы приложения. Перезапустите установку."));
            if (upgrade) {
                string tmp=Path.Combine(stage,".pending");
                var record=System.Text.Encoding.ASCII.GetBytes("SayGoose\n"+id+"\n"+before);
                using (var file=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                    file.Write(record,0,record.Length);
                    file.Flush(true);
                }
                File.Move(tmp,journal);
                Directory.Move(root, previous);
            }
            try { Directory.Move(stage, root); }
            catch {
                if (upgrade && !Directory.Exists(root)) Recover(journal);
                throw;
            }
            committed=true;
            if (upgrade) File.Delete(journal);
        } finally {
            if (!test && !committed) CleanWorkspace(stage,parent,".sg-");
        }
        if(test)return;
        if (!Maintenance.Register()) throw RegistrationError();
        using(var key=Microsoft.Win32.Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run",true)){
            if(key!=null && Maintenance.OwnsRun(key.GetValue("FlowVoice") as string,root))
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
            Console.Error.WriteLine(Explain(ex));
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
            } catch (Exception ex) { Console.Error.WriteLine(Explain(ex)); return 2; }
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
            language.AccessibleName=T("Language", "Язык");
            heading.Text=T("Install SayGoose", "Установка SayGoose");
            string turbo=T("1.83 GB","1,83 ГБ"), tiny=T("283 MB","283 МБ");
            mixed.Text=T("High accuracy","Высокая точность")+"  ·  Whisper Turbo  ·  ≈ "+turbo;
            detail.Text=T("Choose Turbo for names, technical terms and mixed languages. It can take longer on a slower CPU.",
                          "Для имён, терминов и речи на разных языках. На слабом процессоре распознавание может занять больше времени.");
            light.Text=T("Fast","Быстрый режим")+"  ·  Whisper Tiny  ·  ≈ "+tiny;
            speed.Text=T("Choose Tiny on a slower PC or when RAM is low. It may make more mistakes when switching languages.",
                         "Для медленных ПК или при нехватке оперативной памяти. Может чаще ошибаться при смене языка.");
            gpu.Text=T("NVIDIA acceleration (CUDA)  ·  Optional, +1.2 GB",
                       "Ускорение NVIDIA (CUDA)  ·  По желанию, +1,2 ГБ");
            help.Text=T("Uses a compatible NVIDIA graphics card to speed up recognition. It doesn’t improve accuracy. Leave off for Intel, AMD or if unsure.",
                        "Ускоряет распознавание на совместимых видеокартах NVIDIA. На точность не влияет. Для Intel, AMD или если сомневаетесь, оставьте выключенным.");
            apply.Text=T("Apply this mode to my existing dictation settings",
                         "Применить режим к текущим настройкам диктовки");
            string size=light.Checked ? tiny : turbo;
            if(gpu.Checked) size=light.Checked ? T("1.5 GB","1,5 ГБ") : T("3 GB","3 ГБ");
            info.Text=T("Download on first install ≈ "+size+"\nSetup needs internet access. The model works offline and detects languages automatically.",
                        "Загрузка при первой установке ≈ "+size+"\nДля установки нужен интернет. Модель сама определяет язык и работает без сети.");
            button.Text=T("Install", "Установить");
        };
        language.SelectedIndexChanged+=(s,e)=>refresh();
        light.CheckedChanged+=(s,e)=>refresh();
        gpu.CheckedChanged+=(s,e)=>refresh();
        language.SelectedIndex=System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru" ? 1 : 0;
        form.Controls.AddRange(new Control[]{heading,language,mixed,detail,light,speed,gpu,help,apply,info,button});
        Maintenance.Primary(button);
        bool ready=false, finishing=false, closeAfter=false;
        CancellationTokenSource pending=null;
        Action cancel=()=>{
            if(pending==null || finishing || pending.IsCancellationRequested) return;
            button.Enabled=button.Visible=false;
            info.Text=T("Cancelling… Waiting for the current operation to finish.",
                        "Отменяем установку. Ждём завершения текущей операции.");
            pending.Cancel();
        };
        form.KeyPreview=true;
        form.KeyDown+=(s,e)=>{
            if(pending!=null && e.KeyCode==Keys.Escape){
                e.SuppressKeyPress=true;
                cancel();
            }
        };
        form.FormClosing+=(s,e)=>{
            if(pending==null) return;
            e.Cancel=true;
            closeAfter=true;
            cancel();
        };
        button.Click+=async(s,e)=>{
            if(pending!=null){cancel();return;}
            if(ready){
                try { Process.Start(Path.Combine(root,"Flow.exe")); }
                catch(Exception) {
                    MessageBox.Show(T("SayGoose is installed but could not start. Try again or open it from the Start menu.",
                                      "SayGoose установлен, но не запустился. Повторите попытку или откройте его через меню «Пуск»."),
                                    "SayGoose");
                    return;
                }
                form.Close();
                return;
            }
            pending=new CancellationTokenSource();
            var stop=pending.Token;
            bool cuda=gpu.Checked;
            fast=light.Checked;
            applyMode=apply.Visible && apply.Checked;
            gpu.Enabled=language.Enabled=light.Enabled=mixed.Enabled=apply.Enabled=false;
            button.Text=T("Cancel","Отмена");
            Action<string> progress=message=>form.BeginInvoke((Action)(()=>{
                if(!stop.IsCancellationRequested && pending!=null && pending.Token==stop) info.Text=message;
            }));
            Action commit=()=>form.Invoke((Action)(()=>{
                finishing=true;
                button.Enabled=button.Visible=false;
                info.Text=T("Finishing setup…","Завершаем установку…");
            }));
            try {
                await Task.Run(()=>Install(false,cuda,progress,stop,commit));
                heading.Text=T("SayGoose is ready", "SayGoose установлен");
                info.Text=T("Open SayGoose now or find it in the Start menu.", "Приложение доступно через меню «Пуск».");
                button.Text=T("Open SayGoose", "Запустить");
                ready=true;
            } catch(OperationCanceledException) {
                refresh();
                info.Text=T("Setup cancelled. You can try again.", "Установка отменена. Можно повторить попытку.");
            } catch(Exception err) {
                MessageBox.Show(Explain(err),"SayGoose");
                refresh();
            } finally {
                pending.Dispose();
                pending=null;
                finishing=false;
                button.Enabled=button.Visible=true;
                gpu.Enabled=language.Enabled=light.Enabled=mixed.Enabled=apply.Enabled=!ready;
                if(closeAfter) form.Close();
            }
        };
        Application.Run(form);
        return 0;
    }
}
