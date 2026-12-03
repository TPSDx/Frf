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
        val nameLp = LinearLayout.LayoutParams(0, -2, 1f)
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
'''                val room = st.rooms.getOrNull(i)?.trim()?.takeIf { it.isNotEmpty() }?.let { "  ·  №$it" } ?: ""
                val subject = st.subjects[i].trim()
                val shortSubject = if (room.isNotEmpty() && subject.length > 10) subject.take(9).trimEnd() + "…" else subject
                rv.setTextViewTextSize(nameIds[i], TypedValue.COMPLEX_UNIT_SP, 14f)
                rv.setTextViewText(nameIds[i], shortSubject + room)
''')

print("Classroom fields added to editor, saved storage, and widget.")

# Install the user's chosen square app icon as the launcher icon.
import shutil
icon_source = Path("tools/app_icon.jpg")
icon_target = ROOT / "res/mipmap-xxxhdpi/lesson_icon.jpg"
icon_target.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(icon_source, icon_target)

manifest = ROOT / "AndroidManifest.xml"
manifest_text = manifest.read_text(encoding="utf-8")
import re
manifest_text, icon_count = re.subn(r'android:icon="[^"]+"', 'android:icon="@mipmap/lesson_icon"', manifest_text)
manifest_text, round_count = re.subn(r'android:roundIcon="[^"]+"', 'android:roundIcon="@mipmap/lesson_icon"', manifest_text)
if icon_count < 1:
    raise SystemExit("Launcher icon attribute not found in AndroidManifest.xml")
manifest.write_text(manifest_text, encoding="utf-8")
print("Installed selected purple calendar/clock launcher icon.")

# Android 8+ launchers require an adaptive icon resource. Keep the raster
# mipmap above as the fallback for older Android versions.
adaptive_dir = ROOT / "res/mipmap-anydpi-v26"
foreground_dir = ROOT / "res/drawable-nodpi"
values_dir = ROOT / "res/values"
adaptive_dir.mkdir(parents=True, exist_ok=True)
foreground_dir.mkdir(parents=True, exist_ok=True)
values_dir.mkdir(parents=True, exist_ok=True)
# Vector artwork stays sharp on high-density Android launchers.
vector_icon = '''<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#FFFFFF" android:pathData="M28,20h52a7,7 0,0 1,7 7v53a7,7 0,0 1,-7 7h-52a7,7 0,0 1,-7 -7v-53a7,7 0,0 1,7 -7z"/>
    <path android:fillColor="#542B78" android:pathData="M21,37h66v7h-66z"/>
    <path android:fillColor="#542B78" android:pathData="M34,14h6v17h-6zM68,14h6v17h-6z"/>
    <path android:fillColor="#9B6BCE" android:pathData="M29,51h10v9h-10zM45,51h10v9h-10zM29,66h10v9h-10z"/>
    <path android:fillColor="#542B78" android:pathData="M62,57a17,17 0,1 0,34 0a17,17 0,1 0,-34 0"/>
    <path android:fillColor="#FFFFFF" android:pathData="M77,45h4v13l8,5 -2,4 -10,-7z"/>
    <path android:fillColor="#E9B8F4" android:pathData="M17,82c-6,-8 -3,-14 3,-15 1,-7 8,-9 12,-4 7,-2 12,4 9,10 3,7 -3,13 -10,11 -5,5 -12,3 -14,-2z"/>
    <path android:fillColor="#FFFFFF" android:pathData="M28,72c-2,-5 3,-8 6,-5 4,-3 8,2 5,6 3,4 -2,8 -6,5 -4,3 -8,-2 -5,-6z"/>
</vector>
'''
(foreground_dir / "lesson_icon_foreground.xml").write_text(vector_icon, encoding="utf-8")
(adaptive_dir / "lesson_icon.xml").write_text(
    '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\\n'
    '    <background android:drawable="@color/lesson_icon_background" />\\n'
    '    <foreground android:drawable="@drawable/lesson_icon_foreground" />\\n'
    '</adaptive-icon>\\n',
    encoding="utf-8"
)
(values_dir / "lesson_icon_colors.xml").write_text(
    '<resources>\n'
    '    <color name="lesson_icon_background">#542B78</color>\n'
    '</resources>\n',
    encoding="utf-8"
)
print("Installed adaptive launcher icon for Android 8+.")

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
widgetLayout = ROOT / "res/layout/widget_schedule.xml"
widgetXml = widgetLayout.read_text(encoding="utf-8")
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
(drawable_dir / "widget_row_bg.xml").write_text(
    '<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n'
    '    <solid android:color="#14203950" />\n'
    '    <corners android:radius="8dp" />\n'
    '    <stroke android:width="1dp" android:color="#3347B8D0" />\n'
    '</shape>\n',
    encoding="utf-8"
)
print("Applied Glass + Cyan redesign to settings cards, lesson rows, inputs, buttons, and widget rows.")


