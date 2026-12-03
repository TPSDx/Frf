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
    audit_parts.append(f"\\n===== {source_file} =====\\n")
    audit_parts.append(source_file.read_text(encoding="utf-8"))
for source_file in sorted((ROOT / "res").rglob("*.xml")):
    if "layout" in str(source_file) or "values" in str(source_file):
        audit_parts.append(f"\\n===== {source_file} =====\\n")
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
'''        row.addView(name, nameLp)

        val roomRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        roomRow.addView(text("Кабинет", 12f, muted))
        val roomEdit = edit("№", room).apply {
            inputType = android.text.InputType.TYPE_CLASS_NUMBER
        }
        val roomLp = LinearLayout.LayoutParams(dp(88), -2)
        roomLp.leftMargin = dp(10)
        roomRow.addView(roomEdit, roomLp)
        val roomRowLp = LinearLayout.LayoutParams(-1, -2)
        roomRowLp.topMargin = dp(7)
        row.addView(roomRow, roomRowLp)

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
            val name = row.getChildAt(1) as EditText
            val roomRow = row.getChildAt(2) as LinearLayout
            val room = roomRow.getChildAt(1) as EditText
            val timeRow = row.getChildAt(3) as LinearLayout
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
                val shortSubject = if (room.isNotEmpty() && subject.length > 14) subject.take(13).trimEnd() + "…" else subject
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
shutil.copyfile(icon_source, foreground_dir / "lesson_icon_foreground.jpg")
(adaptive_dir / "lesson_icon.xml").write_text(
    '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
    '    <background android:drawable="@color/lesson_icon_background" />\n'
    '    <foreground android:drawable="@drawable/lesson_icon_foreground" />\n'
    '</adaptive-icon>\n',
    encoding="utf-8"
)
(values_dir / "lesson_icon_colors.xml").write_text(
    '<resources>\n'
    '    <color name="lesson_icon_background">#542B78</color>\n'
    '</resources>\n',
    encoding="utf-8"
)
print("Installed adaptive launcher icon for Android 8+.")

