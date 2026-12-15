// Run only on our own temporary tree. No registry or credential access.
using System;
using System.IO;

class RemovalProbe {
    static void Check(bool ok) {
        if (!ok) throw new Exception("Unexpected removal result");
    }

    static void Main() {
        string work = Path.Combine(Path.GetTempPath(), "FlowRemoveQA-" + Guid.NewGuid().ToString("N"));
        string root = Path.Combine(work, "app");
        string data = Path.Combine(work, "data");
        Directory.CreateDirectory(root);
        Directory.CreateDirectory(data);
        string db = Path.Combine(data,"flow.sqlite");
        string keep = Path.Combine(root,"notes.txt");
        string outside = Path.Combine(work,"outside.txt");
        string model = Path.Combine(data, "models", "tiny");
        Directory.CreateDirectory(model);
        File.WriteAllText(db,"test");
        File.WriteAllText(Path.Combine(model,"model.bin"),"sample");
        File.WriteAllText(Path.Combine(model,"personal.txt"),"keep");
        File.WriteAllText(outside,"keep");
        foreach (bool purge in new[] {false,true}) {
            File.WriteAllText(Path.Combine(root,"Flow.exe"),"app");
            File.WriteAllText(Path.Combine(root,"main.py"),"main");
            Maintenance.Prepare(root);
            File.WriteAllText(keep,"keep");
            File.AppendAllText(Path.Combine(root,"flow.files"),"..\\outside.txt\n");
            bool blocked = false;
            try { Maintenance.RemoveFiles(root,data,purge); }
            catch(InvalidDataException) { blocked = true; }
            Check(blocked && File.Exists(db) && File.Exists(Path.Combine(root,"Flow.exe")));
            File.Delete(keep);
            File.Delete(Path.Combine(root,"flow.files"));
            Maintenance.Prepare(root);
            File.WriteAllText(keep,"keep");
            var rev = Path.Combine(root, "flow-" + new string('a',64));
            Directory.CreateDirectory(rev);
            File.WriteAllText(Path.Combine(rev,"main.py"),"update");
            var locked=Path.Combine(data,"flow.lock");
            File.WriteAllText(locked,"test");
            bool refused = false;
            try { Maintenance.RemoveFiles(root,data,purge); }
            catch(IOException) { refused=true; }
            Check(refused && File.Exists(db));
            File.Delete(locked);
            Maintenance.RemoveFiles(root,data,purge);
            Check(!File.Exists(Path.Combine(root,"Flow.exe")) && !Directory.Exists(rev));
            Check(File.Exists(db)!=purge && File.Exists(Path.Combine(model,"model.bin"))!=purge);
            Check(File.Exists(keep) && File.Exists(outside) && File.Exists(Path.Combine(model,"personal.txt")));
            File.Delete(keep);
            if(!purge) Console.WriteLine("Keep data OK");
        }
        File.Delete(Path.Combine(model,"personal.txt"));
        Directory.Delete(model);
        Directory.Delete(Path.GetDirectoryName(model));
        Directory.Delete(data);
        Directory.Delete(root);
        File.Delete(outside);
        Directory.Delete(work);
        Console.WriteLine("Purge, active lock, unrelated files and traversal checks OK");
    }
}
