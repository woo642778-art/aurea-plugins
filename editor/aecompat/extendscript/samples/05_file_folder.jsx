// 05_file_folder.jsx — in-memory File/Folder, alert/confirm/writeLn, $.
// File/Folder here never touch the real disk; the host decides persistence.

var folder = new Folder("/aecompat-samples");
folder.create();

var report = new File("/aecompat-samples/report.txt");
report.open("w");
report.writeln("aecompat report");
report.writeln("os=" + $.os);
report.write("done");
report.close();

var readBack = new File("/aecompat-samples/report.txt");
readBack.open("r");
var firstLine = readBack.readln();
readBack.close();

if (confirm("Show the report summary?")) {
    alert("First line: " + firstLine);
}
writeLn("Sample05 done: files=" + folder.getFiles().length);
