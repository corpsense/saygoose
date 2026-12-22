using System;
using System.IO;
using System.Drawing;
using System.Linq;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using Microsoft.Win32;

internal static class Maintenance {
    const string Key = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\FlowVoice";
    const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
    static readonly string Local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static readonly string Root = Path.Combine(Local,"Programs","FlowVoice");
    static readonly string Data = Path.Combine(Local,"FlowVoice");
    static readonly bool Russian = File.Exists(Path.Combine(Root, "setup-ru"));
    static string T(string en, string ru) { return Russian ? ru : en; }
    static readonly string Launcher = Path.Combine(Root,"Flow.exe");
    static readonly StringComparer Paths = StringComparer.OrdinalIgnoreCase;

    [DllImport("advapi32.dll", EntryPoint="CredDeleteW", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool DeleteCredential(string name, int type, int flags);

    internal static void MenuShortcut() {
        string programs=Environment.GetFolderPath(Environment.SpecialFolder.Programs);
        string current=Path.Combine(programs,"SayGoose.lnk");
        string previous=Path.Combine(programs,"Flow.lnk");
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link=shell.CreateShortcut(current);
        if (File.Exists(current) && !Paths.Equals((string)link.TargetPath,Launcher)) return;
        link.TargetPath=Launcher;
        link.Description="SayGoose";
        link.WorkingDirectory=Root;
        link.IconLocation=Launcher+",0";
        link.Save();
        if (File.Exists(previous) && Paths.Equals((string)shell.CreateShortcut(previous).TargetPath,Launcher))
            File.Delete(previous);
    }

    internal static void Brand(Form form) {
        form.BackColor=Color.FromArgb(251,250,246);
        form.ForeColor=Color.FromArgb(23,24,22);
        form.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        var mark=new PictureBox {Location=new Point(24,16), Size=new Size(35,35),
            Image=form.Icon.ToBitmap(), SizeMode=PictureBoxSizeMode.Zoom,
            AccessibleName="SayGoose",TabStop=false};
        form.Controls.Add(mark);
    }

    internal static void Primary(Button button) {
        button.FlatStyle=FlatStyle.Flat;
        button.FlatAppearance.BorderSize=0;
        button.BackColor=Color.FromArgb(23,24,22);
        button.ForeColor=Color.FromArgb(251,250,246);
        button.Cursor=Cursors.Hand;
    }

    static bool RegistrationMatches(RegistryKey key) {
        // Older or interrupted registrations may have only one of these two fields.
        // Every field present must point to this installation.
        object location=key.GetValue("InstallLocation");
        object command=key.GetValue("UninstallString");
        if (location==null && command==null) return false;
        if (location!=null && (!(location is string) ||
            !Paths.Equals(((string)location).TrimEnd('\\'),Root))) return false;
        return command==null || (command is string &&
            Paths.Equals(((string)command).Trim(),"\""+Launcher+"\" --uninstall"));
    }

    internal static bool CanRegister() {
        using (var key=Registry.CurrentUser.OpenSubKey(Key))
            return key==null || RegistrationMatches(key);
    }

    public static bool Register() {
        using (var key=Registry.CurrentUser.CreateSubKey(Key)) {
            if ((key.ValueCount!=0 || key.SubKeyCount!=0) && !RegistrationMatches(key)) return false;
            key.SetValue("InstallLocation",Root);
            key.SetValue("UninstallString","\""+Launcher+"\" --uninstall");
            key.SetValue("DisplayName","SayGoose");
            var version = typeof(Maintenance).Assembly.GetName().Version;
            key.SetValue("DisplayVersion",version.ToString(3));
            key.SetValue("Publisher","corpsense");
            key.SetValue("DisplayIcon",Launcher);
            key.SetValue("NoModify",1);
            key.SetValue("NoRepair",1);
            return true;
        }
    }

    // The setup staging directory contains only extracted distribution files.
    public static void Prepare(string stage) {
        string prefix=Path.GetFullPath(stage).TrimEnd('\\')+"\\";
        var files=StageFiles(prefix).Select(p=>p.Substring(prefix.Length)).ToArray();
        File.WriteAllLines(Path.Combine(prefix,"flow.files"),files);
    }

    internal static void CheckPath(string path) {
        if ((File.GetAttributes(path) & FileAttributes.ReparsePoint)!=0)
            throw new InvalidDataException(T("SayGoose found a link inside its folder and stopped.",
                                             "В папке SayGoose обнаружена ссылка. Операция остановлена."));
    }

    // Check each directory before descending. Never follow links while indexing or cleaning a stage.
    static IEnumerable<string> StageFiles(string folder) {
        CheckPath(folder);
        foreach (var file in Directory.EnumerateFiles(folder)) {
            CheckPath(file);
            yield return file;
        }
        foreach (var sub in Directory.EnumerateDirectories(folder))
            foreach (var file in StageFiles(sub)) yield return file;
    }

    internal static void RemoveStage(string folder) {
        CheckPath(folder);
        foreach (var file in Directory.EnumerateFiles(folder)) {
            CheckPath(file);
            File.Delete(file);
        }
        foreach (var sub in Directory.EnumerateDirectories(folder)) RemoveStage(sub);
        Directory.Delete(folder);
    }

    // Only the two commands written by the launcher and the Python client belong to us.
    internal static bool OwnsRun(string cmd, string root) {
        if (String.IsNullOrWhiteSpace(cmd)) return false;
        string launcher=Path.Combine(root,"Flow.exe");
        string python=Path.Combine(root,@".tools\py\pythonw.exe");
        string script=Path.Combine(root,"main.py");
        return Paths.Equals(cmd.Trim(),"\""+launcher+"\" --tray") ||
               Paths.Equals(cmd.Trim(),"\""+python+"\" \""+script+"\" --tray");
    }

    static bool Cache(string relative) {
        return Regex.IsMatch(relative,@"(^|\\)__pycache__\\[^\\]+\.cpython-312(\.opt-[12])?\.pyc$");
    }

    static void Collect(string folder, string prefix, HashSet<string> files,
                        List<string> targets, List<string> dirs, bool personal) {
        if (!Directory.Exists(folder)) return;
        CheckPath(folder);
        foreach (var f in Directory.EnumerateFiles(folder)) {
            string rel=f.Substring(prefix.Length);
            bool match=files.Contains(rel);
            if (personal) {
                match |= Regex.IsMatch(rel,@"^models\\(gigaam-v4|tiny|small|turbo|large-v3)\\(config\.json|preprocessor_config\.json|tokenizer\.json|model\.bin|vocabulary\.(txt|json)|v4_ctc\.int8\.onnx|v4_ctc_e2e_vocab\.txt|LICENSE\.txt)(\.tmp)?$");
                match |= Regex.IsMatch(rel,@"^models\\(gigaam-v4|tiny|small|turbo|large-v3)\\[0-9a-f]{40}-[0-9]+\.chunk$");
                match |= Regex.IsMatch(rel,@"^updates\\Flow-[0-9]+\.[0-9]+\.[0-9]+\.exe$");
            } else {
                match |= Cache(rel);
                if (Regex.IsMatch(rel,@"^flow-[0-9a-f]{64}\\[^\\]+$"))
                    match |= files.Contains(Path.GetFileName(f));
            }
            if (match) {
                CheckPath(f);
                targets.Add(f);
            }
        }
        foreach (string sub in Directory.EnumerateDirectories(folder)) {
            string rel=sub.Substring(prefix.Length);
            if (personal ? Regex.IsMatch(rel,@"^(updates|models(\\(gigaam-v4|tiny|small|turbo|large-v3))?)$")
                         : rel==".tools" || rel.StartsWith(".tools\\") || rel=="seed" ||
                           rel=="__pycache__" || Regex.IsMatch(rel,@"^flow-[0-9a-f]{64}$")) {
                Collect(sub,prefix,files,targets,dirs,personal);
            }
        }
        dirs.Add(folder);
    }

    internal static HashSet<string> Inventory(string root) {
        string index=Path.Combine(root,"flow.files");
        CheckPath(index);
        var files=new HashSet<string>(File.ReadAllLines(index),Paths);
        if (!files.Contains("Flow.exe") || !files.Contains("main.py") ||
            files.Any(r=>String.IsNullOrEmpty(r) || Path.IsPathRooted(r) || r.Contains(':') ||
                         r.Contains('/') || r.Split('\\').Any(s=>s==".." || s=="." || s=="")))
            throw new InvalidDataException(T("Invalid SayGoose file list.", "Некорректный список файлов SayGoose."));
        return files;
    }

    internal static void RemoveFiles(string root, string data, bool purge) {
        root=Path.GetFullPath(root).TrimEnd('\\');
        data=Path.GetFullPath(data).TrimEnd('\\');
        CheckPath(root);
        if (Directory.Exists(data)) CheckPath(data);
        if (File.Exists(Path.Combine(data,"flow.lock")))
            throw new IOException(T("Quit the app from the system tray first.", "Сначала выйдите из SayGoose через системный трей."));
        string index=Path.Combine(root,"flow.files");
        var files=Inventory(root);
        files.Remove("Flow.exe");
        files.Remove("flow.files");
        files.Add("flow.active");
        files.Add("flow.previous");
        CheckPath(Path.Combine(root,"Flow.exe"));
        var targets=new List<string>();
        var dirs=new List<string>();
        Collect(root,root+"\\",files,targets,dirs,false);
        if (purge) {
            var known=new HashSet<string>(new[]{"flow.sqlite","flow.sqlite-wal","flow.sqlite-shm",
                "flow.sqlite-journal"},Paths);
            Collect(data,data+"\\",known,targets,dirs,true);
        }
        foreach (string f in targets) File.Delete(f);
        File.Delete(Path.Combine(root,"Flow.exe"));
        File.Delete(index);
        foreach (string dir in dirs)
            if (!Directory.EnumerateFileSystemEntries(dir).Any()) Directory.Delete(dir);
    }

    static void RemoveIntegration(bool purge) {
        if (purge && !DeleteCredential("FlowVoice/OpenAI",1,0) && Marshal.GetLastWin32Error()!=1168)
            throw new IOException(T("Could not remove the saved OpenAI key.", "Не удалось удалить сохранённый ключ OpenAI."));
        using (var run=Registry.CurrentUser.OpenSubKey(RunKey,true)) {
            if (run!=null) {
                string cmd=run.GetValue("FlowVoice") as string;
                if (OwnsRun(cmd,Root))
                    run.DeleteValue("FlowVoice",false);
            }
        }
        foreach (var name in new[] {"SayGoose.lnk", "Flow.lnk"}) {
            string shortcut=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),name);
            if (File.Exists(shortcut)) {
                dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
                if (Paths.Equals((string)shell.CreateShortcut(shortcut).TargetPath,Launcher))
                    File.Delete(shortcut);
            }
        }
        using (var registration=Registry.CurrentUser.OpenSubKey(Key)) {
            if (registration==null || registration.SubKeyCount!=0 || !RegistrationMatches(registration)) return;
        }
        Registry.CurrentUser.DeleteSubKey(Key,false);
    }

    internal static int Uninstall(bool copy) {
        if (copy) {
            if (!Paths.Equals(Application.ExecutablePath,Launcher)) return 1;
            // Windows locks an executing image. Run the confirmation dialog from a temporary copy.
            string helper=Path.Combine(Path.GetTempPath(),"FlowRemove-"+Guid.NewGuid().ToString("N")+".exe");
            File.Copy(Launcher,helper);
            var child=new ProcessStartInfo(helper,"--remove-flow");
            child.UseShellExecute=false;
            child.WorkingDirectory=Path.GetTempPath();
            Process.Start(child);
            return 0;
        }
        CheckPath(Path.GetDirectoryName(Root));
        CheckPath(Root);
        if (!File.Exists(Path.Combine(Root,"flow.files")) || !File.Exists(Launcher)) return 1;
        Application.EnableVisualStyles();
        bool purge;
        using (var dialog=new Form {
            Text=T("Uninstall SayGoose", "Удаление SayGoose"), StartPosition=FormStartPosition.CenterScreen,
            ClientSize=new Size(500,222), Font=new Font("Segoe UI",10),
            FormBorderStyle=FormBorderStyle.FixedDialog, MaximizeBox=false, MinimizeBox=false
        }) {
            Brand(dialog);
            var title=new Label {Text=T("Uninstall SayGoose from this PC?", "Удалить SayGoose с компьютера?"), Font=new Font("Segoe UI",14,FontStyle.Bold),
                AutoSize=true,Location=new Point(72,18)};
            var note=new Label {Text=T("Your data will stay on this PC unless you choose to remove it. You can use it again if you reinstall SayGoose.", "По умолчанию ваши данные останутся на компьютере. Если вы установите SayGoose снова, они будут доступны."),
                Location=new Point(22,62),Size=new Size(455,48)};
            var erase=new CheckBox {Text=T("Also delete my history, recordings, dictionary, settings, API key and downloaded models", "Также удалить историю, записи, словарь, настройки, ключ API и загруженные модели"),
                Location=new Point(23,110),Size=new Size(452,52)};
            var cancel=new Button {Text=T("Cancel", "Отмена"),Location=new Point(178,172),Size=new Size(120,34),DialogResult=DialogResult.Cancel};
            var remove=new Button {Text=T("Uninstall SayGoose", "Удалить SayGoose"),Location=new Point(308,172),Size=new Size(170,34),DialogResult=DialogResult.OK};
            dialog.Controls.AddRange(new Control[]{title,note,erase,cancel,remove});
            dialog.CancelButton=cancel;
            dialog.AcceptButton=cancel;
            if (dialog.ShowDialog()!=DialogResult.OK) return 0;
            purge=erase.Checked;
        }
        if (purge && MessageBox.Show(T("Permanently delete SayGoose, history, recordings, settings, dictionary, API key and models?", "Безвозвратно удалить SayGoose, историю, записи, настройки, словарь, ключ API и модели?"),
                T("Delete SayGoose data", "Удаление данных SayGoose"),MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)
            return 0;
        RemoveFiles(Root,Data,purge);
        RemoveIntegration(purge);
        MessageBox.Show(purge ? T("SayGoose and your data have been removed.", "SayGoose и данные удалены.")
                              : T("SayGoose has been uninstalled. Your data was kept.", "SayGoose удалён. Данные сохранены."),"SayGoose");
        return 0;
    }
}
