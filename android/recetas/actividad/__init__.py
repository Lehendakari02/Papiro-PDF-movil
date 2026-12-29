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
- Python can share a PDF (files/papiro-compartir.txt names it, in
  files/compartir): Android's "Compartir" list opens, and the app picked
  reads the copy through a small provider of our own (PapiroShare, added to
  the manifest), which lends only that folder, only for reading.
- Python can have a photo that Qt cannot read (HEIC) turned into a JPEG
  (files/papiro-foto.txt).
- Results of other screens reach Qt: the activity kept them for its own
  listeners only, so Android's file chooser ("Abrir") came back with nothing.

And in AssetExtract, which unpacks the Python bundle the first time the app
starts: it wrote a line in Android's log for every file and read the packed
data 512 bytes at a time.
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
                if ("papiro-compartir.txt".equals(path)) {
                    papiroShare(new File(folder, path));
                    return;
                }
                if ("papiro-foto.txt".equals(path)) {
                    new File(folder, path).delete();
                    new Thread(new Runnable() {
                        public void run() { papiroPhoto(folder); }
                    }).start();
                    return;
                }
                if (!"papiro-salir.txt".equals(path)) return;
                new File(folder, path).delete();
                runOnUiThread(new Runnable() {
                    public void run() { moveTaskToBack(true); }
                });
            }
        };
        papiroLeaveWatch.startWatching();
    }

    // Papiro: a photo Qt cannot read (HEIC, mostly), files/foto.entrada, as a
    // JPEG upright and no longer than a printed page needs, files/foto.salida
    // (empty if Android cannot read it either).
    private void papiroPhoto(File folder) {
        File partial = new File(folder, "foto.parcial");
        try (java.io.OutputStream out = new java.io.FileOutputStream(partial)) {
            android.graphics.Bitmap photo = android.graphics.ImageDecoder.decodeBitmap(
                android.graphics.ImageDecoder.createSource(new File(folder, "foto.entrada")),
                new android.graphics.ImageDecoder.OnHeaderDecodedListener() {
                    public void onHeaderDecoded(android.graphics.ImageDecoder decoder,
                            android.graphics.ImageDecoder.ImageInfo info, android.graphics.ImageDecoder.Source source) {
                        decoder.setAllocator(android.graphics.ImageDecoder.ALLOCATOR_SOFTWARE);
                        int longest = Math.max(info.getSize().getWidth(), info.getSize().getHeight());
                        if (longest > 3508) decoder.setTargetSize(
                            Math.max(1, (int) (info.getSize().getWidth() * 3508L / longest)),
                            Math.max(1, (int) (info.getSize().getHeight() * 3508L / longest)));
                    }
                });
            photo.compress(android.graphics.Bitmap.CompressFormat.JPEG, 90, out);
            Log.i(TAG, "Papiro: foto convertida");
        } catch (Exception | OutOfMemoryError e) {
            Log.w(TAG, "Papiro: foto que no se puede leer", e);
            try { new java.io.FileOutputStream(partial).close(); } catch (java.io.IOException again) { }
        }
        partial.renameTo(new File(folder, "foto.salida"));
    }

    // Papiro: "Compartir" with the copy Python left in files/compartir.
    private void papiroShare(File note) {
        String name;
        try {
            name = new String(java.nio.file.Files.readAllBytes(note.toPath()), "UTF-8").trim();
        } catch (Exception e) {
            Log.e(TAG, "Papiro: no se pudo leer " + note, e);
            return;
        }
        note.delete();
        android.net.Uri uri = new android.net.Uri.Builder().scheme("content")
                .authority(getPackageName() + ".compartir").appendPath(name).build();
        final Intent send = new Intent(Intent.ACTION_SEND);
        send.setType("application/pdf");
        send.putExtra(Intent.EXTRA_STREAM, uri);
        send.setClipData(android.content.ClipData.newRawUri(name, uri));
        send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        Log.i(TAG, "Papiro: compartir " + uri);
        runOnUiThread(new Runnable() {
            public void run() { startActivity(Intent.createChooser(send, null)); }
        });
    }
'''


# The provider: other apps read files/compartir/NAME, nothing else, only
# while Android lends them that address (the "Compartir" they were sent).
PROVIDER = r'''package org.kivy.android;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileNotFoundException;

public class PapiroShare extends ContentProvider {
    public boolean onCreate() { return true; }

    private File file(Uri uri) throws FileNotFoundException {
        String name = uri.getLastPathSegment();
        File folder = new File(getContext().getFilesDir(), "compartir");
        if (name == null || name.startsWith(".") || name.contains("/") || uri.getPathSegments().size() != 1)
            throw new FileNotFoundException(String.valueOf(uri));
        File file = new File(folder, name);
        if (!file.isFile()) throw new FileNotFoundException(String.valueOf(uri));
        return file;
    }

    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (!"r".equals(mode)) throw new FileNotFoundException("solo lectura");
        return ParcelFileDescriptor.open(file(uri), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    public String getType(Uri uri) { return "application/pdf"; }

    public Cursor query(Uri uri, String[] projection, String selection, String[] args, String order) {
        File file;
        try { file = file(uri); } catch (FileNotFoundException e) { return null; }
        if (projection == null) projection = new String[] {OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor cursor = new MatrixCursor(projection, 1);
        Object[] row = new Object[projection.length];
        for (int i = 0; i < projection.length; i++) {
            if (OpenableColumns.DISPLAY_NAME.equals(projection[i])) row[i] = file.getName();
            else if (OpenableColumns.SIZE.equals(projection[i])) row[i] = file.length();
        }
        cursor.addRow(row);
        return cursor;
    }

    public Uri insert(Uri uri, ContentValues values) { return null; }
    public int delete(Uri uri, String selection, String[] args) { return 0; }
    public int update(Uri uri, ContentValues values, String selection, String[] args) { return 0; }
}
'''

MANIFEST_END = "    </application>"
MANIFEST_PROVIDER = (
    '        <provider android:name="org.kivy.android.PapiroShare"\n'
    '                  android:authorities="{{ args.package }}.compartir"\n'
    '                  android:exported="false" android:grantUriPermissions="true" />\n')


# (old, new, what) in AssetExtract.java.
UNPACK = (
    ('            Log.v("python", "extracting " + entry.getName());\n', "", "a log line per file"),
    ("new GZIPInputStream(new BufferedInputStream(assetStream, 8192))",
     "new GZIPInputStream(assetStream, 1 << 16)", "the size of what is read"),
)


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        raise RuntimeError(f"python-for-android's Java changed: {what} not found once")
    return text.replace(old, new)


class ActivityRecipe(PythonRecipe):
    version = "6"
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
        (activity.parent / "PapiroShare.java").write_text(PROVIDER, encoding="utf-8")
        extract = activity.parents[2] / "renpy" / "android" / "AssetExtract.java"
        text = extract.read_text(encoding="utf-8")
        for old, new, what in UNPACK:
            text = replace_once(text, old, new, what)
        extract.unlink()
        extract.write_text(text, encoding="utf-8")
        manifest = Path(self.ctx.bootstrap.build_dir, "templates", "AndroidManifest.tmpl.xml")
        text = replace_once(manifest.read_text(encoding="utf-8"), MANIFEST_END,
                            MANIFEST_PROVIDER + MANIFEST_END, "</application> in the manifest")
        manifest.unlink()
        manifest.write_text(text, encoding="utf-8")
        info("Actividad: todas las teclas a la app y PDF recibidos de otras apps")


recipe = ActivityRecipe()
