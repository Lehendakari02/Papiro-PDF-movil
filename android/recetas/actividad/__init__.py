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
- Python, and nobody else, sends the app to the background
  (files/papiro-salir.txt): Qt did it at times with a Back already used.
- Python can share a PDF (files/papiro-compartir.txt names it, in
  files/compartir): Android's "Compartir" list opens, and the app picked
  reads the copy through a small provider of our own (PapiroShare, added to
  the manifest), which lends only that folder, only for reading.
- Python can have a photo that Qt cannot read (HEIC) turned into a JPEG
  (files/papiro-foto.txt).
- Python can have a text said by the phone's voices (files/papiro-voz.txt,
  see app/voces.py): only those that work inside the phone. The manifest asks
  to see Android's voice engines, hidden from apps since Android 11.
- Python can have a photo taken with the phone's camera app
  (files/papiro-camara.txt names it, in files/camara): that app writes it
  there, lent through PapiroShare, so Papiro needs no camera permission.
- Python can print a PDF (files/papiro-imprimir.txt: its path, how many
  sheets it has and what to say if the phone cannot): Android's own printing
  screen opens with it.
- Python can sign with a certificate installed in the phone, whose key never
  leaves Android (files/papiro-certificado.txt).
- Python can put a new version of the app on (files/papiro-instalar.txt names
  the .apk, in files/actualizacion, already checked): Android's own installing
  screen opens and asks.
- Python can keep the screen on while the page goes by itself or is read
  aloud (files/papiro-despierta.txt).
- Coming back to the app never leaves it blank: Qt sometimes misses the
  surface Android gives it (files/papiro-vivo.txt says that all is well).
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
        final java.util.ArrayList<android.net.Uri> several = Intent.ACTION_SEND_MULTIPLE.equals(intent.getAction())
            ? intent.<android.net.Uri>getParcelableArrayListExtra(Intent.EXTRA_STREAM) : null;
        if (several != null && several.size() == 1) uri = several.get(0);
        final File arriving = new File(new File(getFilesDir(), "documentos"), ".llegando");
        if (uri != null) {
            final android.net.Uri source = uri;
            new Thread(new Runnable() {
                public void run() {
                    File target = papiroCopy(source, arriving);
                    new File(getFilesDir(), "papiro-trae.txt").delete();
                    if (target != null) papiroTell("papiro-abrir.txt", target.getAbsolutePath() + "\n" + source + "\n");
                }
            }).start();
        } else if (several != null && several.size() > 1) {
            // Each in a folder of its own: two photos can have the same name.
            new Thread(new Runnable() {
                public void run() {
                    File folder = new File(arriving, "varios-" + System.currentTimeMillis());
                    StringBuilder paths = new StringBuilder();
                    for (int i = 0; i < several.size(); i++) {
                        File target = several.get(i) == null ? null : papiroCopy(several.get(i), new File(folder, "" + i));
                        if (target != null) paths.append(target.getAbsolutePath()).append("\n");
                    }
                    new File(getFilesDir(), "papiro-trae.txt").delete();
                    if (paths.length() > 0) papiroTell("papiro-varios.txt", paths.toString());
                }
            }).start();
        }
    }

    private File papiroCopy(android.net.Uri uri, File folder) {
        String name = null;
        try (android.database.Cursor cursor = getContentResolver().query(uri,
                new String[] {android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) name = cursor.getString(0);
        } catch (Exception e) {
            Log.w(TAG, "Papiro: sin nombre para " + uri);
        }
        if (name == null || name.isEmpty()) name = uri.getLastPathSegment();
        if (name == null || name.isEmpty()) name = "documento.pdf";
        name = name.replaceAll("[/\\\\:*?\"<>|\\p{Cntrl}]", "_").replaceAll("^[. ]+", "");
        if (name.isEmpty()) name = "documento.pdf";
        if (name.lastIndexOf('.') < name.length() - 6 || name.lastIndexOf('.') < 1) {
            // No ending: the one of the kind Android says it is.
            String ending = android.webkit.MimeTypeMap.getSingleton()
                .getExtensionFromMimeType(getContentResolver().getType(uri));
            name += "." + (ending == null ? "pdf" : ending);
        }
        // A name may take 255 bytes, and the app puts things after it («(2)», «-firmado»).
        int dot = name.lastIndexOf('.');
        while (name.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 180 && dot > 1) {
            int cut = Character.isLowSurrogate(name.charAt(dot - 1)) ? 2 : 1;
            name = name.substring(0, dot - cut) + name.substring(dot);
            dot -= cut;
        }
        papiroTell("papiro-trae.txt", name);  // from a slow place (Drive) it takes a while: the screen says it
        // Received apart: Python gives it its place, never over a copy with
        // things saved in it (app/documentos.py).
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
            boolean full = getFilesDir().getUsableSpace() < (1 << 20);
            papiroTell("papiro-fallo.txt", (full ? "space" : "unreachable") + "\n" + name);
            return null;
        }
        if (!partial.renameTo(target)) {
            Log.e(TAG, "Papiro: no se pudo guardar " + target);
            return null;
        }
        Log.i(TAG, "Papiro: recibido " + target);
        return target;
    }

    private void papiroTell(String name, String what) {
        File partial = new File(getFilesDir(), name + ".parcial");
        try (java.io.FileWriter writer = new java.io.FileWriter(partial)) {
            writer.write(what);
        } catch (Exception e) {
            Log.e(TAG, "Papiro: no se pudo avisar de " + what, e);
            return;
        }
        partial.renameTo(new File(getFilesDir(), name));
    }

    // Papiro: Python asks to leave (a Back with nothing to close, or once
    // "¿Guardar los cambios?" is answered) by writing files/papiro-salir.txt:
    // the app goes to the background.
    //
    // Only then. Qt calls moveTaskToBack for a Back that nobody took, but now
    // and then it believes so of one that was: if its other thread is quick
    // enough to see to the key before this one asks, the answer is lost
    // (QWindowSystemInterface::flushWindowSystemEvents with an empty queue
    // says "not taken"). Back closed a panel and the app went away with it.
    @Override
    public boolean moveTaskToBack(boolean nonRoot) {
        Log.i(TAG, "Papiro: Qt daba por no atendido un Atrás");
        return false;
    }

    // Where one writes, Qt has a view of Android's nobody sees. With a keyboard
    // of keys Android marks the one in use with a grey box, which stayed there.
    private void papiroNoGrey() {
        if (android.os.Build.VERSION.SDK_INT < 26) return;
        getWindow().getDecorView().getViewTreeObserver().addOnGlobalFocusChangeListener(
                new android.view.ViewTreeObserver.OnGlobalFocusChangeListener() {
            public void onGlobalFocusChanged(android.view.View before, android.view.View now) {
                if (now != null) now.setDefaultFocusHighlightEnabled(false);
            }
        });
    }

    // Before Android 11 nobody tells Qt that Back put the keyboard away: it
    // went on believing it there, and took the next Back to put it away again,
    // so one did nothing. Qt is told here, with its own method.
    private boolean papiroKeyboard;
    private void papiroWatchKeyboard() {
        if (android.os.Build.VERSION.SDK_INT >= 30) return;
        final android.view.View view = getWindow().getDecorView();
        view.getViewTreeObserver().addOnGlobalLayoutListener(new android.view.ViewTreeObserver.OnGlobalLayoutListener() {
            public void onGlobalLayout() {
                android.view.WindowInsets insets = view.getRootWindowInsets();
                if (insets == null) return;
                boolean there = insets.getSystemWindowInsetBottom() - insets.getStableInsetBottom()
                    > 80 * getResources().getDisplayMetrics().density;
                if (papiroKeyboard && !there) papiroKeyboardGone();
                papiroKeyboard = there;
            }
        });
    }

    // A Back that gets here is not for the keyboard: the phone gives it first.
    // (With one of keys, Qt believes the one of the screen there and nothing shows.)
    @Override
    public boolean dispatchKeyEvent(android.view.KeyEvent event) {
        if (android.os.Build.VERSION.SDK_INT < 30 && !papiroKeyboard && event.getAction() == android.view.KeyEvent.ACTION_DOWN
                && event.getKeyCode() == android.view.KeyEvent.KEYCODE_BACK) papiroKeyboardGone();
        return super.dispatchKeyEvent(event);
    }

    private void papiroKeyboardGone() {
        try {
            Object from = this;
            for (String name : new String[] {"m_delegate", "m_inputDelegate"}) {
                java.lang.reflect.Field field = null;
                for (Class<?> kind = from.getClass(); kind != null && field == null; kind = kind.getSuperclass()) {
                    try { field = kind.getDeclaredField(name); } catch (NoSuchFieldException e) { }
                }
                field.setAccessible(true);
                from = field.get(from);
            }
            java.lang.reflect.Method tell = from.getClass().getDeclaredMethod("setKeyboardVisibility", boolean.class, long.class);
            tell.setAccessible(true);
            tell.invoke(from, false, System.nanoTime());
            Log.i(TAG, "Papiro: el teclado ya no está");
        } catch (Exception e) {
            Log.w(TAG, "Papiro: Qt no sabe que el teclado ya no está", e);
        }
    }

    // Coming back to the app, Qt asks Android for a new surface to draw on and
    // waits. If Android gives it before Qt has written down that it asked
    // (QAndroidPlatformWindow::setSurface, m_androidSurfaceCreated), Qt lets it
    // go by and waits for ever: a blank app, one time in some sixty. So each
    // time the screen of Papiro says it is there (files/papiro-vivo.txt, see
    // main.py); if it does not, it is given the surface again, and if that is
    // not enough, a new one.
    private volatile boolean papiroAnswered;
    private boolean papiroEver;      // it has answered since the app started
    private final android.os.Handler papiroClock = new android.os.Handler(android.os.Looper.getMainLooper());

    @Override
    protected void onResume() {
        super.onResume();
        papiroClock.removeCallbacksAndMessages(null);
        papiroLook(1, papiroEver ? 1000 : 20000);
    }

    @Override
    protected void onPause() {
        papiroClock.removeCallbacksAndMessages(null);
        // Not in onResume, which python-for-android also calls by itself; and with
        // two apps on the screen Qt is not told of the pause, so it says nothing.
        if (!isInMultiWindowMode()) papiroAnswered = false;
        super.onPause();
    }

    private void papiroLook(final int time, long wait) {
        papiroClock.postDelayed(new Runnable() {
            public void run() {
                if (papiroAnswered) {
                    papiroEver = true;
                    if (time > 1) Log.w(TAG, "Papiro: la pantalla ya contesta, vez " + time);
                    return;
                }
                StringBuilder seen = new StringBuilder();
                papiroSurfaces(getWindow().getDecorView(), time % 3 == 0, seen);
                Log.w(TAG, "Papiro: la pantalla no contesta, vez " + time + ", superficies:" + seen);
                if (time < 8) papiroLook(time + 1, 1000);
            }
        }, wait);
    }

    private void papiroSurfaces(android.view.View view, boolean anew, StringBuilder told) {
        if (view instanceof android.view.SurfaceView && view instanceof android.view.SurfaceHolder.Callback) {
            final android.view.SurfaceView seen = (android.view.SurfaceView) view;
            final android.view.SurfaceHolder holder = seen.getHolder();
            boolean valid = holder.getSurface().isValid();
            told.append(" SurfaceView ").append(valid);
            if (anew) {
                seen.setVisibility(android.view.View.INVISIBLE);
                seen.postDelayed(new Runnable() {  // not in papiroClock: a pause would leave it hidden
                    public void run() { seen.setVisibility(android.view.View.VISIBLE); }
                }, 50);
            } else if (valid) {
                ((android.view.SurfaceHolder.Callback) view).surfaceChanged(
                        holder, android.graphics.PixelFormat.RGBA_8888, view.getWidth(), view.getHeight());
            }
        } else if (view instanceof android.view.TextureView) {
            android.view.TextureView seen = (android.view.TextureView) view;
            told.append(" TextureView ").append(seen.isAvailable());
            if (seen.isAvailable() && seen.getSurfaceTextureListener() != null)
                seen.getSurfaceTextureListener().onSurfaceTextureAvailable(
                        seen.getSurfaceTexture(), view.getWidth(), view.getHeight());
        } else if (view instanceof android.view.ViewGroup) {
            android.view.ViewGroup group = (android.view.ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) papiroSurfaces(group.getChildAt(i), anew, told);
        }
    }

    private void papiroToBack() {
        super.moveTaskToBack(true);
    }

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
                if ("papiro-imprimir.txt".equals(path)) {
                    papiroPrint(new File(folder, path));
                    return;
                }
                if ("papiro-instalar.txt".equals(path)) {
                    papiroInstall(new File(folder, path));
                    return;
                }
                if ("papiro-certificado.txt".equals(path)) {
                    papiroCertificate(new File(folder, path));
                    return;
                }
                if ("papiro-foto.txt".equals(path)) {
                    new File(folder, path).delete();
                    new Thread(new Runnable() {
                        public void run() { papiroPhoto(folder); }
                    }).start();
                    return;
                }
                if ("papiro-camara.txt".equals(path)) {
                    papiroCamera(new File(folder, path));
                    return;
                }
                if ("papiro-voz.txt".equals(path)) {
                    papiroVoiceOrder(new File(folder, path));
                    return;
                }
                if ("papiro-despierta.txt".equals(path)) {
                    papiroAwake(papiroRead(new File(folder, path)).startsWith("1"));
                    return;
                }
                if ("papiro-tono.txt".equals(path)) {
                    papiroIcons(papiroRead(new File(folder, path)).startsWith("claro"));
                    return;
                }
                if ("papiro-vivo.txt".equals(path)) {
                    papiroAnswered = true;
                    return;
                }
                if (!"papiro-salir.txt".equals(path)) return;
                new File(folder, path).delete();
                runOnUiThread(new Runnable() {
                    public void run() { papiroToBack(); }
                });
            }
        };
        papiroLeaveWatch.startWatching();
    }

    // Papiro: a new version of the app, to Android's installing screen. It is
    // only put over this one if both are signed with the same key.
    private void papiroInstall(File note) {
        final String name = papiroRead(note).trim();
        note.delete();
        if (name.isEmpty()) return;  // the same order seen twice
        android.net.Uri uri = new android.net.Uri.Builder().scheme("content")
                .authority(getPackageName() + ".compartir").appendPath("actualizacion").appendPath(name).build();
        final Intent install = new Intent(Intent.ACTION_VIEW);
        install.setDataAndType(uri, "application/vnd.android.package-archive");
        install.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        Log.i(TAG, "Papiro: instalar " + name);
        runOnUiThread(new Runnable() {
            public void run() {
                try {
                    startActivity(install);
                } catch (Exception e) {
                    Log.w(TAG, "Papiro: Android no deja instalar", e);
                }
            }
        });
    }

    // Papiro: a PDF made by Python, as it is, to Android's printing screen.
    // The printer, the paper and the copies are chosen there.
    private void papiroPrint(File note) {
        final String[] said = papiroRead(note).split("\n");
        note.delete();
        if (said.length < 2) return;  // the same order seen twice
        final File file = new File(said[0]);
        final int count = Integer.parseInt(said[1].trim());
        final String trouble = said.length > 2 ? said[2] : "";
        runOnUiThread(new Runnable() {
            public void run() {
                try {
                    ((android.print.PrintManager) getSystemService(PRINT_SERVICE)).print(
                        file.getName(), papiroPages(file, count), null);
                    Log.i(TAG, "Papiro: imprimir " + file.getName());
                } catch (Exception e) {
                    Log.w(TAG, "Papiro: no se puede imprimir", e);
                    if (!trouble.isEmpty())
                        android.widget.Toast.makeText(PythonActivity.this, trouble, android.widget.Toast.LENGTH_LONG).show();
                }
            }
        });
    }

    private android.print.PrintDocumentAdapter papiroPages(final File file, final int count) {
        return new android.print.PrintDocumentAdapter() {
            public void onLayout(android.print.PrintAttributes old, android.print.PrintAttributes now,
                    android.os.CancellationSignal cancel, LayoutResultCallback told, android.os.Bundle extras) {
                if (cancel.isCanceled()) { told.onLayoutCancelled(); return; }
                told.onLayoutFinished(new android.print.PrintDocumentInfo.Builder(file.getName())
                    .setContentType(android.print.PrintDocumentInfo.CONTENT_TYPE_DOCUMENT)
                    .setPageCount(count).build(), old == null);
            }

            // (Apart: a big file must not stop the screen.)
            public void onWrite(android.print.PageRange[] pages, final android.os.ParcelFileDescriptor target,
                    final android.os.CancellationSignal cancel, final WriteResultCallback told) {
                new Thread(new Runnable() {
                    public void run() {
                        try (java.io.InputStream in = new java.io.FileInputStream(file);
                             java.io.OutputStream out = new java.io.FileOutputStream(target.getFileDescriptor())) {
                            byte[] buffer = new byte[1 << 16];
                            int read;
                            while ((read = in.read(buffer)) > 0) {
                                if (cancel.isCanceled()) { told.onWriteCancelled(); return; }
                                out.write(buffer, 0, read);
                            }
                            Log.i(TAG, "Papiro: impreso entregado " + file.length());
                            told.onWriteFinished(new android.print.PageRange[] {android.print.PageRange.ALL_PAGES});
                        } catch (Exception e) {
                            Log.w(TAG, "Papiro: impreso sin entregar", e);
                            told.onWriteFailed(null);
                        }
                    }
                }).start();
            }
        };
    }

    // Papiro: signing with a certificate installed in the phone. An order is
    // its number, what to do and, a line each: "elegir" (Android's own list),
    // "leer" ALIAS, or "firmar" ALIAS ALGORITHM DATA (base64). The answer, in
    // files/papiro-certificado-hecho.txt: the number, "si" or "no", and the
    // alias with its certificates, or the signature. The key never leaves
    // Android, which asks for the PIN if it wants one.
    private String papiroKeyLast = "";

    private void papiroCertificate(File note) {
        final String[] order = papiroRead(note).split("\n");
        synchronized (this) {
            if (order.length < 2 || order[0].equals(papiroKeyLast)) return;  // the same order seen twice
            papiroKeyLast = order[0];
        }
        note.delete();
        if ("elegir".equals(order[1])) {
            runOnUiThread(new Runnable() {
                public void run() {
                    try {
                        android.security.KeyChain.choosePrivateKeyAlias(PythonActivity.this,
                            new android.security.KeyChainAliasCallback() {
                                public void alias(String alias) { papiroKeyDo(new String[] {order[0], "leer", alias}); }
                            }, new String[] {"RSA", "EC"}, null, null, -1, null);
                    } catch (Exception e) {
                        Log.w(TAG, "Papiro: sin certificados", e);
                        papiroKeyTold(order[0], null);
                    }
                }
            });
            return;
        }
        new Thread(new Runnable() { public void run() { papiroKeyDo(order); } }).start();
    }

    // (Never on the screen's thread: Android does not let it.)
    private void papiroKeyDo(String[] order) {
        StringBuilder told = new StringBuilder();
        try {
            if (order.length < 3 || order[2] == null) { papiroKeyTold(order[0], null); return; }
            if ("leer".equals(order[1])) {
                java.security.cert.X509Certificate[] chain = android.security.KeyChain.getCertificateChain(this, order[2]);
                if (chain == null || chain.length == 0) { papiroKeyTold(order[0], null); return; }
                told.append(order[2]);
                for (java.security.cert.X509Certificate one : chain)
                    told.append("\n").append(android.util.Base64.encodeToString(one.getEncoded(), android.util.Base64.NO_WRAP));
            } else {
                java.security.Signature signature = java.security.Signature.getInstance(order[3].trim());
                signature.initSign(android.security.KeyChain.getPrivateKey(this, order[2]));
                signature.update(android.util.Base64.decode(order[4].trim(), android.util.Base64.DEFAULT));
                told.append(android.util.Base64.encodeToString(signature.sign(), android.util.Base64.NO_WRAP));
            }
            papiroKeyTold(order[0], told.toString());
        } catch (Exception e) {
            Log.w(TAG, "Papiro: el certificado del móvil no contesta", e);
            papiroKeyTold(order[0], null);
        }
    }

    private synchronized void papiroKeyTold(String number, String what) {
        File partial = new File(getFilesDir(), "papiro-certificado-hecho.txt.parcial");
        try (java.io.FileWriter writer = new java.io.FileWriter(partial)) {
            writer.write(number + (what == null ? "\nno" : "\nsi\n" + what));
        } catch (Exception e) {
            Log.w(TAG, "Papiro: certificado sin apuntar", e);
            return;
        }
        partial.renameTo(new File(getFilesDir(), "papiro-certificado-hecho.txt"));
        Log.i(TAG, "Papiro: certificado del móvil " + (what == null ? "no" : "sí"));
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

    // Papiro: a photo of a sheet, with the phone's own camera app. How it went
    // is left in files/papiro-camara-hecha.txt: "si", "no" (Back in the
    // camera) or "sin" (there is no camera app). Android may close Papiro
    // meanwhile: the answer then comes to the new activity.
    private static final int PAPIRO_CAMERA = 0x5043;

    private void papiroCamera(File note) {
        final String name = papiroRead(note).trim();
        note.delete();
        if (name.isEmpty()) return;  // the same order seen twice
        android.net.Uri uri = new android.net.Uri.Builder().scheme("content")
                .authority(getPackageName() + ".compartir").appendPath("camara").appendPath(name).build();
        final Intent take = new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE);
        take.putExtra(android.provider.MediaStore.EXTRA_OUTPUT, uri);
        take.setClipData(android.content.ClipData.newRawUri(name, uri));
        take.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        runOnUiThread(new Runnable() {
            public void run() {
                try {
                    startActivityForResult(take, PAPIRO_CAMERA);
                } catch (Exception e) {
                    Log.w(TAG, "Papiro: sin cámara", e);
                    papiroCameraTold("sin");
                }
            }
        });
    }

    private void papiroCameraTold(String how) {
        File partial = new File(getFilesDir(), "papiro-camara-hecha.txt.parcial");
        try (java.io.FileWriter writer = new java.io.FileWriter(partial)) {
            writer.write(how);
        } catch (Exception e) {
            Log.w(TAG, "Papiro: cámara sin apuntar", e);
            return;
        }
        partial.renameTo(new File(getFilesDir(), "papiro-camara-hecha.txt"));
        Log.i(TAG, "Papiro: cámara " + how);
    }

    private String papiroRead(File file) {
        try {
            return new String(java.nio.file.Files.readAllBytes(file.toPath()), "UTF-8");
        } catch (Exception e) {
            return "";
        }
    }

    // Papiro: the clock and the battery, dark over light paper. Qt does it
    // from Android 11 on; in Android 10 they were white over white.
    private void papiroIcons(final boolean paper) {
        if (android.os.Build.VERSION.SDK_INT >= 30) return;
        runOnUiThread(new Runnable() {
            public void run() {
                // In the view inside: Android adds up what they all ask for,
                // and in the one of the window Qt puts its own over it.
                android.view.View view = findViewById(android.R.id.content);
                int flags = android.view.View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
                int now = view.getSystemUiVisibility();
                view.setSystemUiVisibility(paper ? now | flags : now & ~flags);
            }
        });
    }

    private void papiroAwake(final boolean on) {
        runOnUiThread(new Runnable() {
            public void run() {
                int flag = android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON;
                if (on) getWindow().addFlags(flag); else getWindow().clearFlags(flag);
            }
        });
    }

    // Papiro: the phone's voices. An order is its number, what to do ("voces",
    // "di", "calla", "adios") and, for "di", the voice, the speed and the
    // text. Where it is goes to files/papiro-voz-ahora.txt: the number and
    // "voces", "palabra FROM LENGTH", "fin", "quitada" (a call, music) or
    // "fallo". All of it one thing at a time (synchronized).
    private android.speech.tts.TextToSpeech papiroVoice;
    private boolean papiroVoiceReady;
    private String papiroVoiceWaiting;      // the order come before the voices were ready
    private String papiroVoiceNow = "";     // the number of what is being said
    private String papiroVoiceLast = "";
    private android.media.AudioFocusRequest papiroSound;

    private synchronized void papiroVoiceTold(String number, String what) {
        File partial = new File(getFilesDir(), "papiro-voz-ahora.txt.parcial");
        try (java.io.FileWriter writer = new java.io.FileWriter(partial)) {
            writer.write(number + " " + what);
        } catch (Exception e) {
            Log.w(TAG, "Papiro: voz sin apuntar", e);
            return;
        }
        partial.renameTo(new File(getFilesDir(), "papiro-voz-ahora.txt"));
    }

    private synchronized void papiroVoiceOrder(File file) {
        String order = papiroRead(file);
        String number = order.split("\n", 2)[0];
        if (number.isEmpty() || number.equals(papiroVoiceLast)) return;  // two orders at once: the last is seen twice
        papiroVoiceLast = number;
        if (papiroVoice != null && papiroVoiceReady) {
            papiroVoiceDo(order);
            return;
        }
        String[] parts = order.split("\n", 3);
        if (parts.length > 1 && (parts[1].equals("calla") || parts[1].equals("adios"))) {
            papiroVoiceWaiting = null;
            return;
        }
        papiroVoiceWaiting = order;
        if (papiroVoice != null) return;
        papiroVoice = new android.speech.tts.TextToSpeech(getApplicationContext(),
            new android.speech.tts.TextToSpeech.OnInitListener() {
                public void onInit(final int status) {
                    // (Apart: the main thread must not wait for the list of voices.)
                    new Thread(new Runnable() { public void run() { papiroVoiceBegun(status); } }).start();
                }
            });
    }

    private synchronized void papiroVoiceBegun(int status) {
        String order = papiroVoiceWaiting;
        papiroVoiceWaiting = null;
        if (papiroVoice == null) return;
        if (status != android.speech.tts.TextToSpeech.SUCCESS) {
            Log.w(TAG, "Papiro: sin voces (" + status + ")");
            papiroVoice.shutdown();
            papiroVoice = null;
            if (order != null) papiroVoiceTold(order.split("\n", 2)[0], "fallo");
            return;
        }
        papiroVoiceReady = true;
        papiroVoice.setAudioAttributes(papiroVoiceKind());
        papiroVoice.setOnUtteranceProgressListener(new android.speech.tts.UtteranceProgressListener() {
            public void onStart(String id) { }
            public void onDone(String id) { papiroVoiceEnded(id, "fin"); }
            public void onError(String id) { papiroVoiceEnded(id, "fallo"); }
            public void onError(String id, int code) { papiroVoiceEnded(id, "fallo"); }
            public void onRangeStart(String id, int start, int end, int frame) {
                papiroVoiceWord(id, start, end);
            }
        });
        if (order != null) papiroVoiceDo(order);
    }

    private synchronized void papiroVoiceWord(String id, int start, int end) {
        if (id.equals(papiroVoiceNow)) papiroVoiceTold(id, "palabra " + start + " " + (end - start));
    }

    private synchronized void papiroVoiceEnded(String id, String how) {
        if (!id.equals(papiroVoiceNow)) return;
        papiroVoiceNow = "";
        papiroVoiceTold(id, how);
    }

    private android.media.AudioAttributes papiroVoiceKind() {
        return new android.media.AudioAttributes.Builder()
            .setUsage(android.media.AudioAttributes.USAGE_MEDIA)
            .setContentType(android.media.AudioAttributes.CONTENT_TYPE_SPEECH).build();
    }

    private void papiroVoiceDo(String order) {
        String[] parts = order.split("\n", 5);
        String number = parts[0], what = parts.length > 1 ? parts[1] : "";
        try {
            if (what.equals("voces")) {
                papiroVoiceList();
                papiroVoiceTold(number, "voces");
            } else if (what.equals("di") && parts.length == 5) {
                android.speech.tts.Voice chosen = null;
                for (android.speech.tts.Voice voice : papiroVoice.getVoices())
                    if (voice.getName().equals(parts[2])) chosen = voice;
                if (!papiroSoundAsked() || chosen == null) {
                    papiroVoiceTold(number, chosen == null ? "fallo" : "quitada");
                    return;
                }
                papiroVoice.setVoice(chosen);
                papiroVoice.setSpeechRate(Float.parseFloat(parts[3]));
                papiroVoiceNow = number;
                if (papiroVoice.speak(parts[4], android.speech.tts.TextToSpeech.QUEUE_FLUSH, null, number)
                        != android.speech.tts.TextToSpeech.SUCCESS) papiroVoiceEnded(number, "fallo");
            } else {
                papiroVoiceNow = "";
                papiroVoice.stop();
                papiroSoundLeft();
                if (what.equals("adios")) {
                    papiroVoice.shutdown();
                    papiroVoice = null;
                    papiroVoiceReady = false;
                }
            }
        } catch (Exception e) {
            Log.w(TAG, "Papiro: la voz ha fallado", e);
            papiroVoiceNow = "";
            papiroVoiceTold(number, "fallo");
        }
    }

    // files/papiro-voces.txt: name, language and quality of each voice that is
    // in the phone. Those that need the network send the text out: never.
    private void papiroVoiceList() throws java.io.IOException {
        StringBuilder list = new StringBuilder();
        java.util.Set<android.speech.tts.Voice> voices = papiroVoice.getVoices();
        if (voices != null) for (android.speech.tts.Voice voice : voices) {
            if (voice.isNetworkConnectionRequired()) continue;
            if (voice.getFeatures() != null && voice.getFeatures().contains(
                    android.speech.tts.TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)) continue;
            java.util.Locale locale = voice.getLocale();
            String country = locale.getCountry();
            list.append(voice.getName()).append('\t')
                .append(new java.util.Locale(locale.getLanguage(), country).toLanguageTag()).append('\t')
                .append(voice.getQuality()).append('\n');
        }
        try (java.io.FileWriter writer = new java.io.FileWriter(new File(getFilesDir(), "papiro-voces.txt"))) {
            writer.write(list.toString());
        }
    }

    // A call or music takes the sound: the voice stops, and goes on from that
    // word when it is asked to.
    private boolean papiroSoundAsked() {
        if (papiroSound != null) return true;
        android.media.AudioManager audio = (android.media.AudioManager) getSystemService(AUDIO_SERVICE);
        android.media.AudioFocusRequest wanted = new android.media.AudioFocusRequest.Builder(
                android.media.AudioManager.AUDIOFOCUS_GAIN)
            .setAudioAttributes(papiroVoiceKind()).setWillPauseWhenDucked(true)
            .setOnAudioFocusChangeListener(new android.media.AudioManager.OnAudioFocusChangeListener() {
                public void onAudioFocusChange(int change) { if (change < 0) papiroSoundTaken(); }
            }).build();
        if (audio.requestAudioFocus(wanted) != android.media.AudioManager.AUDIOFOCUS_REQUEST_GRANTED) return false;
        papiroSound = wanted;
        return true;
    }

    private void papiroSoundLeft() {
        if (papiroSound == null) return;
        ((android.media.AudioManager) getSystemService(AUDIO_SERVICE)).abandonAudioFocusRequest(papiroSound);
        papiroSound = null;
    }

    private synchronized void papiroSoundTaken() {
        String number = papiroVoiceNow;
        papiroVoiceNow = "";
        if (papiroVoice != null) papiroVoice.stop();
        papiroSoundLeft();
        if (!number.isEmpty()) papiroVoiceTold(number, "quitada");
    }

    // Papiro: "Compartir" with the copy Python left in files/compartir.
    private void papiroShare(File note) {
        String[] names;  // one a line
        try {
            names = new String(java.nio.file.Files.readAllBytes(note.toPath()), "UTF-8").trim().split("\\n");
        } catch (Exception e) {
            Log.e(TAG, "Papiro: no se pudo leer " + note, e);
            return;
        }
        note.delete();
        java.util.ArrayList<android.net.Uri> uris = new java.util.ArrayList<android.net.Uri>();
        android.content.ClipData lent = null;
        String kind = null;
        for (String name : names) {
            android.net.Uri uri = new android.net.Uri.Builder().scheme("content")
                    .authority(getPackageName() + ".compartir").appendPath(name).build();
            uris.add(uri);
            if (lent == null) lent = android.content.ClipData.newRawUri(name, uri);
            else lent.addItem(new android.content.ClipData.Item(uri));
            String its = PapiroShare.kind(name);
            kind = kind == null || kind.equals(its) ? its : "*/*";
        }
        final Intent send = new Intent(uris.size() == 1 ? Intent.ACTION_SEND : Intent.ACTION_SEND_MULTIPLE);
        send.setType(kind);
        if (uris.size() == 1) send.putExtra(Intent.EXTRA_STREAM, uris.get(0));
        else send.putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris);
        send.setClipData(lent);
        send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        Log.i(TAG, "Papiro: compartir " + (uris.size() == 1 ? uris.get(0) : uris.size() + " archivos"));
        runOnUiThread(new Runnable() {
            public void run() { startActivity(Intent.createChooser(send, null)); }
        });
    }
'''


# The provider: other apps read files/compartir/NAME, Android's installer
# reads files/actualizacion/NAME, and the camera app
# writes files/camara/NAME (made empty beforehand), nothing else, only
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

    private static boolean camera(Uri uri) { return "camara".equals(folder(uri)); }

    private static String folder(Uri uri) {
        java.util.List<String> parts = uri.getPathSegments();
        if (parts.size() == 1) return "compartir";
        if (parts.size() == 2 && ("camara".equals(parts.get(0)) || "actualizacion".equals(parts.get(0)))) return parts.get(0);
        return null;
    }

    private File file(Uri uri) throws FileNotFoundException {
        String name = uri.getLastPathSegment();
        if (folder(uri) == null || name == null || name.startsWith(".") || name.contains("/"))
            throw new FileNotFoundException(String.valueOf(uri));
        File folder = new File(getContext().getFilesDir(), folder(uri));
        File file = new File(folder, name);
        if (!file.isFile()) throw new FileNotFoundException(String.valueOf(uri));
        return file;
    }

    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (camera(uri)) return ParcelFileDescriptor.open(file(uri), ParcelFileDescriptor.parseMode(mode));
        if (!"r".equals(mode)) throw new FileNotFoundException("solo lectura");
        return ParcelFileDescriptor.open(file(uri), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    public String getType(Uri uri) { return camera(uri) ? "image/jpeg" : kind(uri.getLastPathSegment()); }

    // By the end of its name: a PDF, the data of a form, several copies in a .zip…
    static String kind(String name) {
        String end = name == null ? "" : name.substring(name.lastIndexOf('.') + 1).toLowerCase(java.util.Locale.ROOT);
        if (end.equals("pdf") || end.isEmpty()) return "application/pdf";
        String known = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(end);
        return known == null ? "application/octet-stream" : known;
    }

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
# Since Android 11 an app sees the voice engines only if it says it uses them.
MANIFEST_VOICES = (
    '\n    <queries>\n        <intent>\n'
    '            <action android:name="android.intent.action.TTS_SERVICE" />\n'
    '        </intent>\n    </queries>\n')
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
    version = "16"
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
        text = replace_once(text, AFTER_CREATE, AFTER_CREATE + "        new File(getFilesDir(), \"papiro-trae.txt\").delete();\n"
                            # (Opened again from the recent ones, or after Android closed it, the
                            # address of the first time is still there: that PDF was received then.)
                            "        if (savedInstanceState == null && (getIntent().getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) == 0)\n"
                            "            papiroReceive(getIntent());\n        papiroWatchLeave();\n        papiroNoGrey();\n        papiroWatchKeyboard();\n",
                            "super.onCreate")
        text = replace_once(text, NEW_INTENT,
                            NEW_INTENT + "        setIntent(intent);\n        papiroReceive(intent);\n",
                            "onNewIntent")
        text = replace_once(text, RESULT,
                            RESULT + "        super.onActivityResult(requestCode, resultCode, intent);\n"
                            "        if (requestCode == PAPIRO_CAMERA) papiroCameraTold(resultCode == RESULT_OK ? \"si\" : \"no\");\n",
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
                            MANIFEST_PROVIDER + MANIFEST_END + MANIFEST_VOICES, "</application> in the manifest")
        manifest.unlink()
        manifest.write_text(text, encoding="utf-8")
        info("Actividad: todas las teclas a la app y PDF recibidos de otras apps")


recipe = ActivityRecipe()
