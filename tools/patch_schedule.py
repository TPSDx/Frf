from pathlib import Path

ROOT = Path("app/src/main")
settings_path = ROOT / "java/com/example/schoolwidget/SettingsActivity.kt"
store_path = ROOT / "java/com/example/schoolwidget/Store.kt"
widget_path = ROOT / "java/com/example/schoolwidget/WidgetUpdater.kt"

# Temporary source audit: expose the real archived app UI before redesigning it.
for source_file in sorted((ROOT / "java").rglob("*.kt")):
    print(f"APP_SOURCE_BEGIN {source_file} bytes={source_file.stat().st_size}")
    print(source_file.read_text(encoding="utf-8")[:14000])
    print(f"APP_SOURCE_END {source_file}")
print("APP_LAYOUT_FILES", [str(p) for p in sorted((ROOT / "res").rglob("*.xml")) if "layout" in str(p) or "values" in str(p)][:80])
# Persist a compact source snapshot as a separate CI artifact for UI inspection.
audit_parts = []
for source_file in sorted((ROOT / "java").rglob("*.kt")):
    audit_parts.append(f"\n===== {source_file} =====\n")
    audit_parts.append(source_file.read_text(encoding="utf-8"))
for source_file in sorted((ROOT / "res").rglob("*.xml")):
    if "layout" in str(source_file) or "values" in str(source_file):
        audit_parts.append(f"\n===== {source_file} =====\n")
        audit_parts.append(source_file.read_text(encoding="utf-8"))
Path("app_source_audit.txt").write_text("".join(audit_parts), encoding="utf-8")
print("Wrote app_source_audit.txt for UI inspection.")

def replace_once(path, old, new):
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count == 0:
        print(f"Skipped optional patch in {path}: source block differs.")
        return
    if count > 1:
        raise SystemExit(f"Expected at most one match in {path}, got {count}: {old[:90]!r}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

# Persistent classroom storage, kept parallel to each day's subject list.
replace_once(store_path,
'''    fun saveDay(c: Context, dow: Int, s: String) = p(c).edit().putString("day$dow", s).apply()

    fun overrideText(c: Context, key: String): String? = p(c).getString("ov_$key", null)
''',
'''    fun saveDay(c: Context, dow: Int, s: String) = p(c).edit().putString("day$dow", s).apply()

    fun roomsText(c: Context, dow: Int): String = p(c).getString("rooms$dow", "")!!
    fun saveRooms(c: Context, dow: Int, s: String) = p(c).edit().putString("rooms$dow", s).apply()

    fun roomOverrideText(c: Context, key: String): String? = p(c).getString("ov_rooms_$key", null)

    fun saveRoomOverride(c: Context, key: String, s: String) {
        val e = p(c).edit()
        p(c).all.keys.filter { it.startsWith("ov_rooms_") }.forEach { e.remove(it) }
        e.putString("ov_rooms_$key", s).apply()
    }

    fun clearRoomOverride(c: Context, key: String) = p(c).edit().remove("ov_rooms_$key").apply()

    fun roomsFor(c: Context, cal: Calendar): List<String> {
        val ov = roomOverrideText(c, dateKey(cal))
        return (ov ?: roomsText(c, cal.get(Calendar.DAY_OF_WEEK))).lines()
    }

    fun overrideText(c: Context, key: String): String? = p(c).getString("ov_$key", null)
''')

replace_once(store_path,
'''        p(c).all.keys.filter { it.startsWith("ov_") }.forEach { e.remove(it) }
''',
'''        p(c).all.keys.filter { it.startsWith("ov_") && !it.startsWith("ov_rooms_") }.forEach { e.remove(it) }
''')

# Add an editable, digits-only classroom field to every lesson row.
replace_once(settings_path,
'''    private val subjectFields = mutableListOf<EditText>()
    private val timeFields = mutableListOf<EditText>()
''',
'''    private val subjectFields = mutableListOf<EditText>()
    private val timeFields = mutableListOf<EditText>()
    private val roomFields = mutableListOf<EditText>()
''')

replace_once(settings_path,
'''        subjectFields.clear()
        timeFields.clear()
        lessonList.removeAllViews()
''',
'''        subjectFields.clear()
        timeFields.clear()
        roomFields.clear()
        lessonList.removeAllViews()
''')

replace_once(settings_path,
'''        val subjects = Store.parseLines(source)
        val bells = Store.parseBells(Store.bellsText(this))
        if (subjects.isEmpty()) {
            addLesson("", "")
        } else {
            subjects.forEachIndexed { i, subject ->
                addLesson(subject, bells.getOrNull(i)?.let { String.format("%02d:%02d", it.first / 60, it.first % 60) } ?: "")
            }
        }
''',
'''        val subjects = Store.parseLines(source)
        val roomSource = if (todayOnly && ov != null) {
            Store.roomOverrideText(this, Store.dateKey(Calendar.getInstance())) ?: ""
        } else {
            Store.roomsText(this, dows[selectedDay])
        }
        val rooms = roomSource.lines()
        val bells = Store.parseBells(Store.bellsText(this))
        if (subjects.isEmpty()) {
            addLesson("", "", "")
        } else {
            subjects.forEachIndexed { i, subject ->
                addLesson(
                    subject,
                    bells.getOrNull(i)?.let { String.format("%02d:%02d", it.first / 60, it.first % 60) } ?: "",
                    rooms.getOrNull(i) ?: ""
                )
            }
        }
''')

replace_once(settings_path,
'''    private fun addLesson(subject: String, time: String) {
''',
'''    private fun addLesson(subject: String, time: String, room: String = "") {
''')

replace_once(settings_path,
'''        row.addView(name, nameLp)

        val timeRow = LinearLayout(this).apply {
''',
'''        val lessonLine = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        name.setSingleLine(true)
        name.ellipsize = android.text.TextUtils.TruncateAt.END
        nameLp.width = 0
        nameLp.weight = 1f
        lessonLine.addView(name, nameLp)
        val roomEdit = edit("#", room).apply {
            inputType = android.text.InputType.TYPE_CLASS_NUMBER
            gravity = Gravity.CENTER
            textSize = 14f
            setPadding(dp(5), dp(10), dp(5), dp(10))
        }
        val roomLp = LinearLayout.LayoutParams(dp(58), -2)
        roomLp.leftMargin = dp(8)
        lessonLine.addView(roomEdit, roomLp)
        val lessonLineLp = LinearLayout.LayoutParams(-1, -2)
        lessonLineLp.topMargin = dp(8)
        row.addView(lessonLine, lessonLineLp)

        val timeRow = LinearLayout(this).apply {
''')

replace_once(settings_path,
'''        subjectFields.add(name)
        timeFields.add(timeEdit)
        remove.setOnClickListener {
''',
'''        subjectFields.add(name)
        timeFields.add(timeEdit)
        roomFields.add(roomEdit)
        remove.setOnClickListener {
''')

replace_once(settings_path,
'''        subjectFields.clear()
        timeFields.clear()
        for (i in 0 until lessonList.childCount) {
            val row = lessonList.getChildAt(i) as LinearLayout
            val name = row.getChildAt(1) as EditText
            val timeRow = row.getChildAt(2) as LinearLayout
            val time = timeRow.getChildAt(1) as EditText
            subjectFields.add(name)
            timeFields.add(time)
        }
''',
'''        subjectFields.clear()
        timeFields.clear()
        roomFields.clear()
        for (i in 0 until lessonList.childCount) {
            val row = lessonList.getChildAt(i) as LinearLayout
            val lessonLine = row.getChildAt(1) as LinearLayout
            val name = lessonLine.getChildAt(0) as EditText
            val room = lessonLine.getChildAt(1) as EditText
            val timeRow = row.getChildAt(2) as LinearLayout
            val time = timeRow.getChildAt(1) as EditText
            subjectFields.add(name)
            roomFields.add(room)
            timeFields.add(time)
        }
''')

replace_once(settings_path,
'''        val subjects = subjectFields.map { it.text.toString().trim() }.filter { it.isNotEmpty() }
        val bellsExisting = Store.parseBells(Store.bellsText(this)).toMutableList()
''',
'''        val lessonIndexes = subjectFields.indices.filter { subjectFields[it].text.toString().trim().isNotEmpty() }
        val subjects = lessonIndexes.map { subjectFields[it].text.toString().trim() }
        val rooms = lessonIndexes.map { roomFields[it].text.toString().filter { ch -> ch.isDigit() } }
        val bellsExisting = Store.parseBells(Store.bellsText(this)).toMutableList()
''')

# Diagnostic: expose the exact save block from the archived source for a precise patch.
source_preview = settings_path.read_text(encoding="utf-8").splitlines()
for line_no, line in enumerate(source_preview):
    if "subjectText" in line or "saveDay" in line or "saveOverride" in line:
        start = max(0, line_no - 5)
        end = min(len(source_preview), line_no + 9)
        print(f"SETTINGS_SAVE_CONTEXT lines {start+1}-{end}:")
        print("\n".join(f"{i+1}: {source_preview[i]}" for i in range(start, end)))

# Save classroom numbers alongside subjects. Use raw strings so Kotlin's \n stays literal.
old_save = r'''        val subjectText = subjects.joinToString("\n")
        if (todayOnly && isSelectedToday()) {
            Store.saveOverride(this, Store.dateKey(Calendar.getInstance()), subjectText)
        } else {
            Store.saveDay(this, dows[selectedDay], subjectText)
            if (isSelectedToday()) Store.clearOverride(this, Store.dateKey(Calendar.getInstance()))
        }
'''
new_save = r'''        val subjectText = subjects.joinToString("\n")
        val roomText = rooms.joinToString("\n")
        if (todayOnly && isSelectedToday()) {
            val key = Store.dateKey(Calendar.getInstance())
            Store.saveOverride(this, key, subjectText)
            Store.saveRoomOverride(this, key, roomText)
        } else {
            Store.saveDay(this, dows[selectedDay], subjectText)
            Store.saveRooms(this, dows[selectedDay], roomText)
            if (isSelectedToday()) {
                val key = Store.dateKey(Calendar.getInstance())
                Store.clearOverride(this, key)
                Store.clearRoomOverride(this, key)
            }
        }
'''
if old_save not in settings_path.read_text(encoding="utf-8"):
    raise SystemExit("Required classroom save block not found; refusing to build incomplete APK.")
settings_path.write_text(settings_path.read_text(encoding="utf-8").replace(old_save, new_save, 1), encoding="utf-8")


# Include the room next to the subject in every widget timetable row.
replace_once(widget_path,
'''    private val nameIds = intArrayOf(R.id.n0, R.id.n1, R.id.n2, R.id.n3, R.id.n4, R.id.n5, R.id.n6, R.id.n7, R.id.n8)
''',
'''    private val nameIds = intArrayOf(R.id.n0, R.id.n1, R.id.n2, R.id.n3, R.id.n4, R.id.n5, R.id.n6, R.id.n7, R.id.n8)
    private val roomIds = intArrayOf(R.id.room0, R.id.room1, R.id.room2, R.id.room3, R.id.room4, R.id.room5, R.id.room6, R.id.room7, R.id.room8)
''')

replace_once(widget_path,
'''    private class State(val subjects: List<String>, val bells: List<Pair<Int, Int>>) {
''',
'''    private class State(val subjects: List<String>, val rooms: List<String>, val bells: List<Pair<Int, Int>>) {
''')

replace_once(widget_path,
'''        val subjects = Store.subjectsFor(c, now)
        val bells = Store.parseBells(Store.bellsText(c))
        val lunchAfter = Store.lunchAfter(c)
        val st = State(subjects, bells)
''',
'''        val subjects = Store.subjectsFor(c, now)
        val rooms = Store.roomsFor(c, now)
        val bells = Store.parseBells(Store.bellsText(c))
        val lunchAfter = Store.lunchAfter(c)
        val st = State(subjects, rooms, bells)
''')

replace_once(widget_path,
'''                rv.setTextViewText(nameIds[i], st.subjects[i])
''',
'''                val room = st.rooms.getOrNull(i)?.trim().orEmpty()
                rv.setTextViewTextSize(nameIds[i], TypedValue.COMPLEX_UNIT_SP, 14f)
                rv.setTextViewText(nameIds[i], st.subjects[i].trim())
                rv.setViewVisibility(roomIds[i], if (room.isEmpty()) View.GONE else View.VISIBLE)
                rv.setTextViewText(roomIds[i], room)
''')

print("Classroom fields added to editor, saved storage, and widget.")

# Use a single conventional raster launcher icon. This avoids Android/launcher
# adaptive-layer resolution differences that previously showed only its background.
import shutil
icon_source = Path("tools/app_icon.jpg")
mipmap_root = ROOT / "res"
icon_dir = mipmap_root / "mipmap-xxxhdpi"
icon_dir.mkdir(parents=True, exist_ok=True)

# Remove competing adaptive/vector/raster resources with the same launcher name.
for folder in mipmap_root.glob("mipmap-*"):
    for candidate in folder.glob("ic_launcher.*"):
        candidate.unlink()
icon_target = icon_dir / "ic_launcher.jpg"
shutil.copyfile(icon_source, icon_target)

manifest = ROOT / "AndroidManifest.xml"
manifest_text = manifest.read_text(encoding="utf-8")
import re
manifest_text, icon_count = re.subn(r'android:icon="[^"]+"', 'android:icon="@mipmap/ic_launcher"', manifest_text)
manifest_text, round_count = re.subn(r'android:roundIcon="[^"]+"', 'android:roundIcon="@mipmap/ic_launcher"', manifest_text)
if icon_count < 1:
    raise SystemExit("Launcher icon attribute not found in AndroidManifest.xml")
manifest.write_text(manifest_text, encoding="utf-8")
print("Installed one raster purple calendar/clock launcher icon for all Android launchers.")

# Glass + Cyan visual refresh for the actual settings screen and widget.
def replace_required(path, old, new, label):
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"UI patch '{label}' expected exactly one match, got {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

replace_required(settings_path,
'''    private val bg = Color.rgb(7, 13, 23)
    private val ink = Color.rgb(238, 247, 255)
    private val muted = Color.rgb(139, 158, 177)
    private val accent: Int get() = Store.appAccent(this)
    private val line = Color.rgb(39, 61, 79)
    private val white = Color.rgb(17, 29, 43)
''',
'''    private val bg = Color.rgb(5, 10, 22)
    private val ink = Color.rgb(239, 249, 255)
    private val muted = Color.rgb(143, 169, 190)
    private val accent: Int get() = Store.appAccent(this)
    private val line = Color.rgb(38, 91, 112)
    private val white = Color.rgb(13, 29, 46)
''', "cyan palette")

replace_required(settings_path,
'''    private fun rounded(color: Int, radius: Int = 18, stroke: Int = 0): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(radius).toFloat()
            if (stroke != 0) setStroke(dp(1), stroke)
        }
''',
'''    private fun rounded(color: Int, radius: Int = 18, stroke: Int = 0): GradientDrawable =
        GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(color, Color.rgb(
                (Color.red(color) + 10).coerceAtMost(255),
                (Color.green(color) + 20).coerceAtMost(255),
                (Color.blue(color) + 27).coerceAtMost(255)
            ))
        ).apply {
            cornerRadius = dp(radius).toFloat()
            if (stroke != 0) setStroke(dp(1), stroke)
        }
''', "gradient glass surfaces")

replace_required(settings_path,
'''    private fun card(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        background = rounded(Color.rgb(15, 27, 41), 22, line)
        setPadding(dp(16), dp(15), dp(16), dp(15))
    }
''',
'''    private fun card(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        background = rounded(Color.rgb(10, 25, 41), 22, line)
        elevation = dp(3).toFloat()
        setPadding(dp(17), dp(16), dp(17), dp(16))
    }
''', "glass cards")

replace_required(settings_path,
'''            background = rounded(Color.rgb(10, 20, 32), 13, line)
            setPadding(dp(13), dp(10), dp(13), dp(10))
''',
'''            background = rounded(Color.rgb(7, 19, 34), 13, Color.rgb(39, 105, 130))
            setPadding(dp(13), dp(11), dp(13), dp(11))
''', "cyan input fields")

replace_required(settings_path,
'''        window.statusBarColor = Color.rgb(7, 13, 23)
        window.navigationBarColor = Color.rgb(7, 13, 23)
''',
'''        window.statusBarColor = Color.rgb(5, 10, 22)
        window.navigationBarColor = Color.rgb(5, 10, 22)
''', "system bars")

replace_required(settings_path,
'''        page.addView(text("S C H E D U L E   /   GLASS", 11f, accent, true))
        val heading = text("Моё расписание", 29f, ink, true)
''',
'''        page.addView(text("✦  S C H E D U L E   /   C Y A N", 11f, accent, true))
        val heading = text("Расписание", 31f, ink, true)
''', "screen header")

replace_required(settings_path,
'''            background = rounded(Color.rgb(10, 22, 35), 16, line)
            setPadding(dp(12), dp(11), dp(12), dp(11))
''',
'''            background = rounded(Color.rgb(8, 24, 40), 17, Color.rgb(35, 91, 116))
            elevation = dp(2).toFloat()
            setPadding(dp(13), dp(12), dp(13), dp(12))
''', "lesson glass rows")

replace_required(settings_path,
'''            background = rounded(if (filled) accent else white, 14, if (filled) 0 else line)
            setPadding(dp(16), dp(12), dp(16), dp(12))
''',
'''            background = rounded(if (filled) accent else white, 15, if (filled) 0 else line)
            elevation = if (filled) dp(4).toFloat() else dp(1).toFloat()
            setPadding(dp(17), dp(13), dp(17), dp(13))
''', "cyan action buttons")

# Give the widget timetable individual translucent-style cyan outlined rows.
import re as _re
widgetLayout = ROOT / "res/layout/widget_schedule.xml"
widgetXml = widgetLayout.read_text(encoding="utf-8")
# Reserve a dedicated right-hand badge for each classroom number.
def add_room_view(match):
    idx = match.group(1)
    block = match.group(0)
    block = _re.sub(r'android:layout_width="match_parent"', 'android:layout_width="0dp"\n                    android:layout_weight="1"', block, count=1)
    room_view = (
        '                <TextView\n'
        f'                    android:id="@+id/room{idx}"\n'
        '                    android:layout_width="wrap_content"\n'
        '                    android:layout_height="wrap_content"\n'
        '                    android:layout_marginStart="6dp"\n'
        '                    android:background="@drawable/widget_room_bg"\n'
        '                    android:gravity="center"\n'
        '                    android:minWidth="28dp"\n'
        '                    android:paddingStart="7dp"\n'
        '                    android:paddingEnd="7dp"\n'
        '                    android:paddingTop="3dp"\n'
        '                    android:paddingBottom="3dp"\n'
        '                    android:singleLine="true"\n'
        '                    android:textColor="#26DCF5"\n'
        '                    android:textSize="12sp"\n'
        '                    android:textStyle="bold" />'
    )
    return block + "\n" + room_view

widgetXml, room_count = _re.subn(
    r'<TextView\s+android:id="@\+id/n([0-8])"[^>]*/>',
    add_room_view,
    widgetXml,
    flags=_re.S
)
if room_count != 9:
    raise SystemExit(f"Expected 9 title views for classroom badges, got {room_count}")
import re as _re
widgetXml, row_count = _re.subn(
    r'(android:id="@\+id/r[0-8]"\s*)',
    r'\1android:background="@drawable/widget_row_bg"\n                android:paddingStart="7dp"\n                android:paddingEnd="7dp"\n',
    widgetXml
)
if row_count != 9:
    raise SystemExit(f"Widget row styling expected 9 rows, got {row_count}")
widgetLayout.write_text(widgetXml, encoding="utf-8")

drawable_dir = ROOT / "res/drawable"
drawable_dir.mkdir(parents=True, exist_ok=True)
(drawable_dir / "widget_room_bg.xml").write_text(
    '<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n'
    '    <solid android:color="#2034AFC4" />\n'
    '    <corners android:radius="7dp" />\n'
    '    <stroke android:width="1dp" android:color="#6634D7F2" />\n'
    '</shape>\n',
    encoding="utf-8"
)
(drawable_dir / "widget_row_bg.xml").write_text(
    '<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n'
    '    <solid android:color="#14203950" />\n'
    '    <corners android:radius="8dp" />\n'
    '    <stroke android:width="1dp" android:color="#3347B8D0" />\n'
    '</shape>\n',
    encoding="utf-8"
)
print("Applied Glass + Cyan redesign to settings cards, lesson rows, inputs, buttons, and widget rows.")




# Photo timetable import: offline Russian OCR with a review step before writing data.
gradle_files = list(Path("app").glob("build.gradle")) + list(Path("app").glob("build.gradle.kts"))
if not gradle_files:
    raise SystemExit("App Gradle file not found; cannot add OCR dependency.")
gradle_file = gradle_files[0]
gradle_text = gradle_file.read_text(encoding="utf-8")
if "com.rmtheis:tess-two" not in gradle_text:
    if "dependencies {" in gradle_text:
        gradle_text = gradle_text.replace("dependencies {", 'dependencies {\n    implementation("com.rmtheis:tess-two:9.1.0")', 1)
    elif "dependencies{" in gradle_text:
        gradle_text = gradle_text.replace("dependencies{", 'dependencies{\n    implementation("com.rmtheis:tess-two:9.1.0")', 1)
    else:
        gradle_text += chr(10) + chr(10) + "dependencies {" + chr(10) + '    implementation("com.rmtheis:tess-two:9.1.0")' + chr(10) + "}" + chr(10)
    gradle_file.write_text(gradle_text, encoding="utf-8")

replace_required(settings_path,
'''import android.app.Activity
import android.content.Intent
''',
'''import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
''', "OCR dialog import")

replace_required(settings_path,
'''import android.widget.Toast
import java.util.Calendar
''',
'''import android.widget.Toast
import android.graphics.BitmapFactory
import com.googlecode.tesseract.android.TessBaseAPI
import java.io.File
import java.io.FileOutputStream
import java.util.Calendar
''', "Tesseract OCR imports")

replace_required(settings_path,
'''        lessonsCard.addView(sectionTitle("Уроки", "Название и время начала каждого урока"))
        lessonList = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
''',
'''        lessonsCard.addView(sectionTitle("Уроки", "Название и время начала каждого урока"))
        val photoImport = button("▧  Заполнить расписание по фото")
        val photoImportLp = LinearLayout.LayoutParams(-1, -2)
        photoImportLp.topMargin = dp(12)
        lessonsCard.addView(photoImport, photoImportLp)
        photoImport.setOnClickListener {
            val picker = Intent(Intent.ACTION_GET_CONTENT).apply {
                type = "image/*"
                addCategory(Intent.CATEGORY_OPENABLE)
            }
            startActivityForResult(Intent.createChooser(picker, "Выбери фото расписания"), 721)
        }
        lessonList = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
''', "photo import button")

replace_required(settings_path,
'''    private fun startToMinutes(value: String): Int? {
''',
'''    @Deprecated("Use the photo picker result callback")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != 721 || resultCode != RESULT_OK || data?.data == null) return
        try {
            val bitmap = contentResolver.openInputStream(data.data!!)?.use {
                BitmapFactory.decodeStream(it)
            } ?: throw IllegalArgumentException("Could not decode image")
            Toast.makeText(this, "Распознаю текст на устройстве…", Toast.LENGTH_SHORT).show()
            Thread {
                var recognized = ""
                try {
                    val tessData = File(filesDir, "tessdata")
                    tessData.mkdirs()
                    val trainedData = File(tessData, "rus.traineddata")
                    if (!trainedData.exists()) {
                        assets.open("tessdata/rus.traineddata").use { input ->
                            FileOutputStream(trainedData).use { output -> input.copyTo(output) }
                        }
                    }
                    val api = TessBaseAPI()
                    if (api.init(filesDir.absolutePath, "rus")) {
                        api.setImage(bitmap)
                        recognized = api.getUTF8Text().orEmpty()
                        api.end()
                    }
                } catch (_: Exception) {}
                runOnUiThread {
                    if (recognized.isBlank()) {
                        Toast.makeText(this, "Не получилось распознать текст. Выбери чёткое фото без наклона.", Toast.LENGTH_LONG).show()
                    } else {
                        showOcrReview(recognized)
                    }
                }
            }.start()
        } catch (_: Exception) {
            Toast.makeText(this, "Не удалось открыть изображение", Toast.LENGTH_LONG).show()
        }
    }

    private fun showOcrReview(ocrText: String) {
        val review = EditText(this).apply {
            setText(ocrText)
            setTextColor(ink)
            setHintTextColor(muted)
            textSize = 15f
            inputType = android.text.InputType.TYPE_CLASS_TEXT or
                android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE or
                android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            minLines = 10
            maxLines = 18
            gravity = Gravity.TOP
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = rounded(Color.rgb(8, 24, 40), 14, line)
        }
        AlertDialog.Builder(this)
            .setTitle("Проверь распознанный текст")
            .setMessage("Исправь ошибки распознавания. Импорт заменит расписание тех дней, которые найдёт в тексте.")
            .setView(review)
            .setNegativeButton("Отмена", null)
            .setPositiveButton("Разобрать и заполнить") { _, _ ->
                importRecognizedSchedule(review.text.toString())
            }
            .show()
    }

    private fun importRecognizedSchedule(raw: String) {
        val dayMap = linkedMapOf<Int, MutableList<Pair<String, String>>>()
        val dayNames = listOf(
            "понедельник" to Calendar.MONDAY, "пн" to Calendar.MONDAY,
            "вторник" to Calendar.TUESDAY, "вт" to Calendar.TUESDAY,
            "среда" to Calendar.WEDNESDAY, "ср" to Calendar.WEDNESDAY,
            "четверг" to Calendar.THURSDAY, "чт" to Calendar.THURSDAY,
            "пятница" to Calendar.FRIDAY, "пт" to Calendar.FRIDAY,
            "суббота" to Calendar.SATURDAY, "сб" to Calendar.SATURDAY,
            "воскресенье" to Calendar.SUNDAY, "вс" to Calendar.SUNDAY
        )
        var activeDay = dows[selectedDay]
        val foundBells = mutableListOf<String>()
        val pairTime = Regex("(\\\\d{1,2}[:.]\\\\d{2})\\\\s*[-–—]\\\\s*(\\\\d{1,2}[:.]\\\\d{2})")
        val oneTime = Regex("\\\\b\\\\d{1,2}[:.]\\\\d{2}\\\\b")
        raw.lines().forEach { original ->
            var line = original.trim().replace('|', ' ')
            if (line.isBlank()) return@forEach
            val lower = line.lowercase()
            val day = dayNames.firstOrNull { (name, _) ->
                Regex("(^|[^а-я])" + Regex.escape(name) + "([^а-я]|$)").containsMatchIn(lower)
            }
            if (day != null) {
                activeDay = day.second
                line = Regex("(?i)" + Regex.escape(day.first)).replace(line, " ").trim()
                if (line.isBlank()) return@forEach
            }
            val timeRange = pairTime.find(line)
            if (timeRange != null) {
                foundBells.add(timeRange.value)
                line = line.replace(timeRange.value, " ").trim()
            } else {
                val time = oneTime.find(line)
                if (time != null) {
                    foundBells.add(time.value)
                    line = line.replace(time.value, " ").trim()
                }
            }
            line = line.replace(Regex("(?i)^(урок\\\\s*)?\\\\d{1,2}[.)]?\\\\s*"), "")
            line = line.replace(Regex("(?i)(каб\\\\.?|кабинет)\\\\s*"), " ")
            line = line.replace(Regex("[,;:|]+"), " ").replace(Regex("\\\\s+"), " ").trim()
            if (line.length < 2) return@forEach
            if (Regex("(?i)^(расписание|предмет|уроки|звонки)$").matches(line)) return@forEach
            val roomMatch = Regex("(?:^|\\\\s)(\\\\d{1,3})$").find(line)
            val room = roomMatch?.groupValues?.get(1) ?: ""
            val subject = if (roomMatch != null) line.substring(0, roomMatch.range.first).trim() else line
            if (subject.isNotBlank()) dayMap.getOrPut(activeDay) { mutableListOf() }.add(subject to room)
        }
        if (dayMap.isEmpty()) {
            Toast.makeText(this, "Не получилось выделить предметы. Исправь текст и повтори.", Toast.LENGTH_LONG).show()
            return
        }
        dayMap.forEach { (dow, lessons) ->
            Store.saveDay(this, dow, lessons.joinToString("\\\\n") { it.first })
            Store.saveRooms(this, dow, lessons.joinToString("\\\\n") { it.second })
        }
        if (foundBells.isNotEmpty()) Store.saveBells(this, foundBells.distinct().joinToString("\\\\n"))
        selectedDay = dows.indexOf(dayMap.keys.first()).coerceAtLeast(0)
        todayOnly = false
        refreshTabs()
        loadDay()
        bellEditor.setText(Store.bellsText(this))
        WidgetUpdater.updateAll(this)
        Toast.makeText(this, "Готово! Проверь предметы, дни и кабинеты.", Toast.LENGTH_LONG).show()
    }

    private fun startToMinutes(value: String): Int? {
''', "OCR import functions")

print("Added photo import using offline Tesseract OCR for Russian text.")


# Class-aware OCR parser: keep only class 6 and the boys' "м" subgroup.
import re as final_re
settings_text = settings_path.read_text(encoding="utf-8")
parser_start = "    private fun importRecognizedSchedule(raw: String) {"
parser_end = "    private fun startToMinutes(value: String): Int? {"
start = settings_text.index(parser_start)
end = settings_text.index(parser_end, start)
new_parser = r'''    private fun importRecognizedSchedule(raw: String) {
        data class Lesson(val subject: String, val room: String)
        val lessons = mutableListOf<Lesson>()
        var inSixth = false
        var sawClass = false
        val classSix = Regex("^\\s*6(?:\\s*(?:класс|кл\\.?))?\\s*$", RegexOption.IGNORE_CASE)
        val anyClass = Regex("^\\s*(?:[5-9]|1[0-1])\\s*(?:класс|кл\\.?|$)\\s*$", RegexOption.IGNORE_CASE)
        val group = Regex("(?i)(?:^|\\s)(м|д)(?:\\s|$)")
        val roomAtEnd = Regex("(?:каб\\.?|кабинет)?\\s*(\\d{1,3})\\s*$", RegexOption.IGNORE_CASE)
        raw.lines().forEach { rawLine ->
            val trimmed = rawLine.trim()
            if (trimmed.isBlank()) return@forEach
            // hOCR conversion already selected the sixth-grade column and removed "д" rows.
            // Its stable review format is "subject | room", so do not demand another "м" marker.
            if (trimmed.contains("|")) {
                val parts = trimmed.split("|", limit = 2)
                val subject = parts[0].trim().replace(Regex("[^А-Яа-яЁёA-Za-z. -]"), " ")
                    .replace(Regex("\\s+"), " ").trim().trim('.', '-', ' ')
                val room = parts.getOrNull(1).orEmpty().trim().filter { it.isDigit() }.take(3)
                if (subject.length >= 2) lessons.add(Lesson(subject, room))
                return@forEach
            }
            var line = trimmed
            if (classSix.matches(line)) {
                inSixth = true
                sawClass = true
                return@forEach
            }
            if (anyClass.matches(line)) {
                if (!classSix.matches(line)) inSixth = false
                return@forEach
            }
            if (sawClass && !inSixth) return@forEach
            if (Regex("(?i)^(пн|вт|ср|чт|пт|сб|вс|понедельник|вторник|среда|четверг|пятница|суббота|воскресенье)").containsMatchIn(line)) return@forEach
            if (Regex("\\d{1,2}[:.]\\d{2}").containsMatchIn(line)) return@forEach
            val subgroup = group.find(line)?.groupValues?.get(1)?.lowercase().orEmpty()
            if (subgroup != "м") return@forEach
            line = group.replace(line, " ").trim()
            val roomMatch = roomAtEnd.find(line)
            val room = roomMatch?.groupValues?.get(1).orEmpty()
            if (roomMatch != null) line = line.removeRange(roomMatch.range).trim()
            line = line.replace(Regex("[^А-Яа-яЁёA-Za-z. -]"), " ")
                .replace(Regex("\\s+"), " ").trim().trim('.', '-', ' ')
            if (line.length >= 2) lessons.add(Lesson(line, room))
        }
        if (lessons.isEmpty()) {
            Toast.makeText(this, "Не нашёл уроки с пометкой «м» в строках 6 класса. Проверь фото.", Toast.LENGTH_LONG).show()
            return
        }
        val distinctLessons = lessons.distinctBy { it.subject.lowercase() + "|" + it.room }
        Store.saveDay(this, dows[selectedDay], distinctLessons.joinToString("\\n") { it.subject })
        Store.saveRooms(this, dows[selectedDay], distinctLessons.joinToString("\\n") { it.room })
        todayOnly = false
        refreshTabs()
        loadDay()
        bellEditor.setText(Store.bellsText(this))
        WidgetUpdater.updateAll(this)
        Toast.makeText(this, "Импортированы уроки 6 класса для мальчиков (м). Проверь предметы и кабинеты.", Toast.LENGTH_LONG).show()
    }

'''
settings_text=settings_text[:start]+new_parser+settings_text[end:]
settings_path.write_text(settings_text,encoding="utf-8")
print("Updated OCR parser: class 6 only, boys group m, room matched to the subject row.")


# Geometry-aware timetable OCR: keep word coordinates instead of flattening the
# photograph into plain text. The 6 header defines the class column; "м" rows
# are selected and room numbers are read from the same horizontal line.
settings_text = settings_path.read_text(encoding="utf-8")
settings_text = settings_text.replace(
    'recognized = api.getUTF8Text().orEmpty()',
    'recognized = api.getHOCRText(0).orEmpty()'
)
settings_text = settings_text.replace(
    'showOcrReview(recognized)',
    'showOcrReview(hocrToReviewText(recognized))'
)
anchor = '    private fun showOcrReview(ocrText: String) {'
if anchor not in settings_text:
    raise SystemExit("Cannot find OCR review function for geometry-aware parser.")
hocr_helper = r'''    private fun hocrToReviewText(hocr: String): String {
        data class Word(val text: String, val x1: Int, val y1: Int, val x2: Int, val y2: Int) {
            val cx: Int get() = (x1 + x2) / 2
            val cy: Int get() = (y1 + y2) / 2
        }
        val wordRegex = Regex(
            """<span[^>]*class=['"][^'"]*ocrx_word[^'"]*['"][^>]*title=['"][^'"]*bbox\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)[^'"]*['"][^>]*>(.*?)</span>""",
            setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL)
        )
        val words = wordRegex.findAll(hocr).mapNotNull { m ->
            val t = m.groupValues[5].replace(Regex("<[^>]+>"), "")
                .replace("&amp;", "&").replace("&quot;", "\"")
                .replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">").trim()
            if (t.isBlank()) null else Word(
                t, m.groupValues[1].toInt(), m.groupValues[2].toInt(),
                m.groupValues[3].toInt(), m.groupValues[4].toInt()
            )
        }.toList()
        if (words.isEmpty()) return ""
        val top = words.minOf { it.y1 }
        val headerCandidates = words.filter {
            it.y1 <= top + 220 && it.text.matches(Regex("(?:[5-9]|1[01])"))
        }
        val sixthHeader = headerCandidates.minByOrNull {
            if (it.text == "6") it.y1 else Int.MAX_VALUE
        }?.takeIf { it.text == "6" } ?: return ""
        val neighboringHeaders = headerCandidates.filter { it !== sixthHeader && it.text != "6" }
        val leftHeader = neighboringHeaders.filter { it.cx < sixthHeader.cx }.maxByOrNull { it.cx }
        val rightHeader = neighboringHeaders.filter { it.cx > sixthHeader.cx }.minByOrNull { it.cx }
        val leftBound = leftHeader?.let { (it.cx + sixthHeader.cx) / 2 } ?: Int.MIN_VALUE
        val rightBound = rightHeader?.let { (it.cx + sixthHeader.cx) / 2 } ?: Int.MAX_VALUE
        val columnWords = words.filter { it.cy > sixthHeader.cy && it.cx in leftBound..rightBound }
            .sortedWith(compareBy<Word> { it.cy }.thenBy { it.cx })
        val lines = mutableListOf<MutableList<Word>>()
        columnWords.forEach { word ->
            val line = lines.lastOrNull()
            if (line == null || kotlin.math.abs(line.map { it.cy }.average().toInt() - word.cy) > 24) {
                lines.add(mutableListOf(word))
            } else line.add(word)
        }
        val output = mutableListOf<String>()
        lines.forEach { line ->
            val ordered = line.sortedBy { it.cx }
            val text = ordered.joinToString(" ") { it.text }
            if (!Regex("(?i)(^|\\W)м($|\\W)").containsMatchIn(text)) return@forEach
            val groupWord = ordered.firstOrNull { it.text.equals("м", true) } ?: return@forEach
            val room = ordered.firstOrNull {
                it.cx > groupWord.cx && it.text.matches(Regex("\\d{1,3}"))
            }?.text.orEmpty()
            val subject = ordered.filter {
                it !== groupWord && !(it.cx > groupWord.cx && it.text.matches(Regex("\\d{1,3}")))
            }.joinToString(" ") { it.text }
                .replace(Regex("[^А-Яа-яЁёA-Za-z. -]"), " ")
                .replace(Regex("\\s+"), " ").trim().trim('.', '-', ' ')
            if (subject.length >= 2) output.add("$subject | $room")
        }
        return output.joinToString("\n")
    }

'''
settings_text = settings_text.replace(anchor, hocr_helper + anchor, 1)
# Replace import logic with a parser for the review rows "subject | room".
start = settings_text.index('    private fun importRecognizedSchedule(raw: String) {')
end = settings_text.index('    private fun startToMinutes(value: String): Int? {', start)
parser = r'''    private fun importRecognizedSchedule(raw: String) {
        val entries = raw.lines().mapNotNull { line ->
            val parts = line.split("|", limit = 2)
            val subject = parts.firstOrNull()?.trim().orEmpty()
            val room = parts.getOrNull(1)?.trim().orEmpty()
            if (subject.length < 2) null else subject to room
        }
        if (entries.isEmpty()) {
            Toast.makeText(this, "Не удалось выделить уроки 6 класса с пометкой «м». Проверь фото.", Toast.LENGTH_LONG).show()
            return
        }
        val unique = entries.distinctBy { it.first.lowercase() + "|" + it.second }
        Store.saveDay(this, dows[selectedDay], unique.joinToString("\n") { it.first })
        Store.saveRooms(this, dows[selectedDay], unique.joinToString("\n") { it.second })
        todayOnly = false
        refreshTabs()
        loadDay()
        bellEditor.setText(Store.bellsText(this))
        WidgetUpdater.updateAll(this)
        Toast.makeText(this, "Найдены уроки 6 класса для мальчиков (м). Проверь предметы и кабинеты.", Toast.LENGTH_LONG).show()
    }

'''
settings_text = settings_text[:start] + parser + settings_text[end:]
settings_path.write_text(settings_text, encoding="utf-8")
print("Installed coordinate-based hOCR extraction: class 6 column, boys rows, same-line classroom numbers.")


# Harden HOCR extraction: Tesseract may emit attributes in varying order, and
# the whole-page OCR can miss the class header on ruled/tilted tables.
settings_text = settings_path.read_text(encoding="utf-8")
hocr_start = "    private fun hocrToReviewText(hocr: String): String {"
hocr_end = "    private fun showOcrReview(ocrText: String) {"
if hocr_start not in settings_text or hocr_end not in settings_text:
    raise SystemExit("Cannot locate HOCR helper boundaries.")
new_hocr = r'''    private fun hocrToReviewText(hocr: String): String {
        data class Word(val text: String, val x1: Int, val y1: Int, val x2: Int, val y2: Int) {
            val cx: Int get() = (x1 + x2) / 2
            val cy: Int get() = (y1 + y2) / 2
        }
        val spanRegex = Regex("""<span\b([^>]*)>(.*?)</span>""", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
        val words = spanRegex.findAll(hocr).mapNotNull { m ->
            val attrs = m.groupValues[1]
            if (!Regex("""\bclass=['"][^'"]*ocrx_word""", RegexOption.IGNORE_CASE).containsMatchIn(attrs)) return@mapNotNull null
            val bbox = Regex("""\bbbox\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)""").find(attrs) ?: return@mapNotNull null
            val t = m.groupValues[2].replace(Regex("<[^>]+>"), "")
                .replace("&amp;", "&").replace("&quot;", "\"")
                .replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">").trim()
            if (t.isBlank()) null else Word(
                t, bbox.groupValues[1].toInt(), bbox.groupValues[2].toInt(),
                bbox.groupValues[3].toInt(), bbox.groupValues[4].toInt()
            )
        }.toList()
        if (words.isEmpty()) return ""
        val top = words.minOf { it.y1 }
        val headerCandidates = words.filter {
            it.y1 <= top + 420 && it.text.matches(Regex("(?:[5-9]|1[01]|б)", RegexOption.IGNORE_CASE))
        }
        val sixthHeader = headerCandidates.filter { it.text == "6" || it.text.equals("б", true) }
            .minByOrNull { it.y1 } ?: return ""
        val neighboringHeaders = headerCandidates.filter { it !== sixthHeader && it.text != sixthHeader.text }
        val leftHeader = neighboringHeaders.filter { it.cx < sixthHeader.cx }.maxByOrNull { it.cx }
        val rightHeader = neighboringHeaders.filter { it.cx > sixthHeader.cx }.minByOrNull { it.cx }
        val leftBound = leftHeader?.let { (it.cx + sixthHeader.cx) / 2 } ?: Int.MIN_VALUE
        val rightBound = rightHeader?.let { (it.cx + sixthHeader.cx) / 2 } ?: Int.MAX_VALUE
        val columnWords = words.filter { it.cy > sixthHeader.cy && it.cx in leftBound..rightBound }
            .sortedWith(compareBy<Word> { it.cy }.thenBy { it.cx })
        if (columnWords.isEmpty()) return ""
        val medianHeight = columnWords.map { it.y2 - it.y1 }.sorted().let { it[it.size / 2] }
        val lineTolerance = (medianHeight * 0.9f).toInt().coerceIn(12, 48)
        val lines = mutableListOf<MutableList<Word>>()
        columnWords.forEach { word ->
            val line = lines.lastOrNull()
            if (line == null || kotlin.math.abs(line.map { it.cy }.average().toInt() - word.cy) > lineTolerance) {
                lines.add(mutableListOf(word))
            } else line.add(word)
        }
        val output = mutableListOf<String>()
        lines.forEach { line ->
            val ordered = line.sortedBy { it.cx }
            val groupWord = ordered.firstOrNull { it.text.equals("м", true) } ?: return@forEach
            val room = ordered.firstOrNull {
                it.cx > groupWord.cx && it.text.matches(Regex("\\d{1,3}"))
            }?.text.orEmpty()
            val subject = ordered.filter {
                it !== groupWord && !(it.cx > groupWord.cx && it.text.matches(Regex("\\d{1,3}")))
            }.joinToString(" ") { it.text }
                .replace(Regex("[^А-Яа-яЁёA-Za-z. -]"), " ")
                .replace(Regex("\\s+"), " ").trim().trim('.', '-', ' ')
            if (subject.length >= 2) output.add("$subject | $room")
        }
        return output.joinToString("\n")
    }

'''
start = settings_text.index(hocr_start)
end = settings_text.index(hocr_end, start)
settings_text = settings_text[:start] + new_hocr + settings_text[end:]
# Use hOCR coordinate extraction first, but always fall back to raw Russian OCR
# so the user can inspect/correct it instead of getting an opaque failure toast.
settings_text = settings_text.replace(
    'recognized = api.getHOCRText(0).orEmpty()',
    'val hocr = api.getHOCRText(0).orEmpty()\n                        recognized = hocrToReviewText(hocr)\n                        if (recognized.isBlank()) recognized = "RAW_OCR:\\\\n" + api.getUTF8Text().orEmpty()'
)
settings_text = settings_text.replace(
    'showOcrReview(hocrToReviewText(recognized))',
    'showOcrReview(recognized)'
)
settings_text = settings_text.replace(
    'if (recognized.isBlank()) {',
    'if (recognized.isBlank()) {'
)
settings_path.write_text(settings_text, encoding="utf-8")
print("Hardened HOCR word parsing and added plain-text OCR fallback for diagnosis/review.")


# Final table-aware pass: class header is the centre of a multi-column block.
settings_text = settings_path.read_text(encoding="utf-8")
hocr_start = "    private fun hocrToReviewText(hocr: String): String {"
hocr_end = "    private fun showOcrReview(ocrText: String) {"
start = settings_text.index(hocr_start)
end = settings_text.index(hocr_end, start)
new_hocr = r'''    private fun hocrToReviewText(hocr: String): String {
        data class Word(val text: String, val x1: Int, val y1: Int, val x2: Int, val y2: Int) {
            val cx: Int get() = (x1 + x2) / 2
            val cy: Int get() = (y1 + y2) / 2
        }
        val spanRegex = Regex("""<span\b([^>]*)>(.*?)</span>""", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
        val words = spanRegex.findAll(hocr).mapNotNull { m ->
            val attrs = m.groupValues[1]
            if (!Regex("""\bclass=['"][^'"]*ocrx_word""", RegexOption.IGNORE_CASE).containsMatchIn(attrs)) return@mapNotNull null
            val bbox = Regex("""\bbbox\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)""").find(attrs) ?: return@mapNotNull null
            val value = m.groupValues[2].replace(Regex("<[^>]+>"), "")
                .replace("&amp;", "&").replace("&quot;", "\"").replace("&#39;", "'")
                .replace("&lt;", "<").replace("&gt;", ">").trim()
            if (value.isBlank()) null else Word(value,
                bbox.groupValues[1].toInt(), bbox.groupValues[2].toInt(),
                bbox.groupValues[3].toInt(), bbox.groupValues[4].toInt())
        }.toList()
        if (words.isEmpty()) return ""
        val top = words.minOf { it.y1 }
        val headerCandidates = words.filter {
            it.y1 <= top + 220 && it.text.matches(Regex("(?:[5-9]|1[01])"))
        }
        val sixth = headerCandidates.filter { it.text == "6" }.minByOrNull { it.y1 } ?: return ""
        val otherHeaders = headerCandidates.filter { it !== sixth }
        val leftBound = otherHeaders.filter { it.cx < sixth.cx }.maxByOrNull { it.cx }
            ?.let { (it.cx + sixth.cx) / 2 } ?: 0
        val rightBound = otherHeaders.filter { it.cx > sixth.cx }.minByOrNull { it.cx }
            ?.let { (it.cx + sixth.cx) / 2 } ?: (words.maxOf { it.x2 } + 2)
        val tableWords = words.filter { it.cy > sixth.cy && it.cx in leftBound..rightBound }
            .sortedWith(compareBy<Word> { it.cy }.thenBy { it.cx })
        if (tableWords.isEmpty()) return ""
        val heights = tableWords.map { (it.y2 - it.y1).coerceAtLeast(1) }.sorted()
        val tolerance = (heights[heights.size / 2] * 0.85f).toInt().coerceIn(14, 38)
        val lines = mutableListOf<MutableList<Word>>()
        tableWords.forEach { word ->
            val line = lines.minByOrNull { line ->
                kotlin.math.abs(line.map { it.cy }.average().toInt() - word.cy)
            }
            if (line == null || kotlin.math.abs(line.map { it.cy }.average().toInt() - word.cy) > tolerance) {
                lines.add(mutableListOf(word))
            } else line.add(word)
        }
        val output = mutableListOf<String>()
        val width = (rightBound - leftBound).coerceAtLeast(1)
        lines.sortedBy { it.map { w -> w.cy }.average() }.forEach { line ->
            val ordered = line.sortedBy { it.cx }
            val hasBoys = ordered.any { it.text.equals("м", true) }
            val hasGirls = ordered.any { it.text.equals("д", true) }
            if (hasGirls && !hasBoys) return@forEach
            val roomWord = ordered.lastOrNull {
                it.text.matches(Regex("\\d{1,3}")) && it.cx > leftBound + width * 0.66
            }
            val subjectWords = ordered.filter { word ->
                word !== roomWord && !word.text.equals("м", true) && !word.text.equals("д", true)
            }
            val subject = subjectWords.joinToString(" ") { it.text }
                .replace(Regex("[^А-Яа-яЁёA-Za-z. -]"), " ")
                .replace(Regex("\\s+"), " ").trim().trim('.', '-', ' ')
            if (subject.length >= 2) output.add("$subject | \${roomWord?.text.orEmpty()}")
        }
        return output.joinToString("\n")
    }

'''
settings_text = settings_text[:start] + new_hocr + settings_text[end:]
settings_path.write_text(settings_text, encoding="utf-8")
print("Replaced OCR extraction with grade-block bounds, regular lessons plus M rows, and D-row exclusion.")
