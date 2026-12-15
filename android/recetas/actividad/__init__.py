"""python-for-android recipe: Papiro's changes to the app's Android activity.

The Qt bootstrap's PythonActivity (the Java side of the app) is changed in
the copy of the bootstrap that goes into the app, before it is packed:

- Every key goes to the app. The activity took any key (not only Back) that
  came after two quiet seconds, showed "Click again to close the app" in
  English and dropped it: the first letter typed after a pause was lost,
  and Back did not reach the app the first time (it must close the search
  before it closes the app). That method is taken out.
- A PDF sent from another app ("Abrir con" from the file manager, or
  "Compartir") is received: it is copied into files/documentos/.llegando (the app
  only has it while that other app lets it) and its path is left in
  files/papiro-abrir.txt, which the Python side watches (see main.py). Both
  when the app starts with it and when it was already open (onNewIntent;
  the activity is "singleTask", so a second app never starts).
- Python can send the app to the background (files/papiro-salir.txt).
- Results of other screens reach Qt: the activity kept them for its own
  listeners only, so Android's file chooser ("Abrir") came back with nothing.
"""

import re
from pathlib import Path

from pythonforandroid.logger import info
from pythonforandroid.recipe import PythonRecipe

DOUBLE_BACK = re.compile(
    r"\n    long lastBackClick = SystemClock\.elapsedRealtime\(\);\n.*?"
    r"return super\.onKeyDown\(keyCode, event\);\n    }\n", re.S)

AFTER_CREATE = "        super.onCreate(savedInstanceState);\n"
NEW_INTENT = "    protected void onNewIntent(Intent intent) {\n"
RESULT = "    protected void onActivityResult(int requestCode, int resultCode, Intent intent) {\n"

RECEIVE = r'''
    // Papiro: a PDF from another app ("Abrir con", "Compartir") is copied into
    // files/documentos and its path left in files/papiro-abrir.txt for Python.
    private void papiroReceive(Intent intent) {
        if (intent == null) return;
        android.net.Uri uri = null;
        if (Intent.ACTION_VIEW.equals(intent.getAction())) uri = intent.getData();
        else if (Intent.ACTION_SEND.equals(intent.getAction()))
            uri = (android.net.Uri) intent.getParcelableExtra(Intent.EXTRA_STREAM);
        if (uri == null) return;
        final android.net.Uri source = uri;
        new Thread(new Runnable() {
            public void run() { papiroCopy(source); }
        }).start();
    }

    private void papiroCopy(android.net.Uri uri) {
        String name = null;
        try (android.database.Cursor cursor = getContentResolver().query(uri,
                new String[] {android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) name = cursor.getString(0);
        } catch (Exception e) {
            Log.w(TAG, "Papiro: sin nombre para " + uri);
        }
        if (name == null || name.isEmpty()) name = uri.getLastPathSegment();
        if (name == null || name.isEmpty()) name = "documento.pdf";
        name = name.replaceAll("[/\\\\:*?\"<>|]", "_");
        if (!name.toLowerCase().endsWith(".pdf")) name += ".pdf";
        // Received apart: Python gives it its place, never over a copy with
        // things saved in it (app/documentos.py).
        File folder = new File(new File(getFilesDir(), "documentos"), ".llegando");
        folder.mkdirs();
        File target = new File(folder, name);
        File partial = new File(folder, name + ".parcial");
        try (java.io.InputStream in = getContentResolver().openInputStream(uri);
             java.io.OutputStream out = new java.io.FileOutputStream(partial)) {
            byte[] buffer = new byte[1 << 16];
            int read;
            while ((read = in.read(buffer)) > 0) out.write(buffer, 0, read);
        } catch (Exception e) {
            Log.e(TAG, "Papiro: no se pudo copiar " + uri, e);
            partial.delete();
            return;
        }
        if (!partial.renameTo(target)) {
            Log.e(TAG, "Papiro: no se pudo guardar " + target);
            return;
        }
        File note = new File(getFilesDir(), "papiro-abrir.txt");
        File notePartial = new File(getFilesDir(), "papiro-abrir.txt.parcial");
        try (java.io.FileWriter writer = new java.io.FileWriter(notePartial)) {
            writer.write(target.getAbsolutePath() + "\n" + uri + "\n");
        } catch (Exception e) {
            Log.e(TAG, "Papiro: no se pudo avisar de " + target, e);
            return;
        }
        notePartial.renameTo(note);
        Log.i(TAG, "Papiro: recibido " + target);
    }

    // Papiro: Python asks to leave (once "¿Guardar los cambios?" is answered)
    // by writing files/papiro-salir.txt: the app goes to the background, as
    // Back does. Qt only does it for a Back that nobody took, and that Back
    // was taken to ask the question.
    private android.os.FileObserver papiroLeaveWatch;

    private void papiroWatchLeave() {
        final File folder = getFilesDir();
        papiroLeaveWatch = new android.os.FileObserver(folder.getAbsolutePath(),
                android.os.FileObserver.CLOSE_WRITE | android.os.FileObserver.MOVED_TO) {
            public void onEvent(int event, String path) {
                if (!"papiro-salir.txt".equals(path)) return;
                new File(folder, path).delete();
                runOnUiThread(new Runnable() {
                    public void run() { moveTaskToBack(true); }
                });
            }
        };
        papiroLeaveWatch.startWatching();
    }
'''


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        raise RuntimeError(f"PythonActivity.java changed: {what} not found once")
    return text.replace(old, new)


class ActivityRecipe(PythonRecipe):
    version = "4"
    depends = ["PySide6"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def build_arch(self, arch):
        activity = Path(self.ctx.bootstrap.build_dir, "src", "main", "java", "org", "kivy",
                        "android", "PythonActivity.java")
        text = activity.read_text(encoding="utf-8")
        text, found = DOUBLE_BACK.subn(lambda match: RECEIVE, text)  # as it is: a plain string would turn its \\n into new lines
        if found != 1:
            raise RuntimeError(f"PythonActivity.java changed: no «Click again» in {activity}")
        text = replace_once(text, AFTER_CREATE, AFTER_CREATE + "        papiroReceive(getIntent());\n        papiroWatchLeave();\n",
                            "super.onCreate")
        text = replace_once(text, NEW_INTENT,
                            NEW_INTENT + "        setIntent(intent);\n        papiroReceive(intent);\n",
                            "onNewIntent")
        text = replace_once(text, RESULT,
                            RESULT + "        super.onActivityResult(requestCode, resultCode, intent);\n",
                            "onActivityResult")
        activity.unlink()  # it may be a link to python-for-android's own copy
        activity.write_text(text, encoding="utf-8")
        info("Actividad: todas las teclas a la app y PDF recibidos de otras apps")


recipe = ActivityRecipe()
