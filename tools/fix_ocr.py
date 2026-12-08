from pathlib import Path
import re

path = Path("app/src/main/java/com/example/schoolwidget/SettingsActivity.kt")
source = path.read_text(encoding="utf-8")
start_marker = "    private fun hocrToReviewText(hocr: String): String {"
end_marker = "    private fun showOcrReview(ocrText: String) {"
if start_marker not in source or end_marker not in source:
    raise SystemExit("Cannot find OCR helper in generated SettingsActivity.kt")
start = source.index(start_marker)
end = source.index(end_marker, start)

replacement = r'''    private fun hocrToReviewText(hocr: String): String {
        data class Word(val text: String, val x1: Int, val y1: Int, val x2: Int, val y2: Int) {
            val cx: Int get() = (x1 + x2) / 2
            val cy: Int get() = (y1 + y2) / 2
        }
        val spanRegex = Regex("""<span\b([^>]*)>(.*?)</span>""", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
        val words = spanRegex.findAll(hocr).mapNotNull { match ->
            val attrs = match.groupValues[1]
            if (!Regex("""\bclass=['"][^'"]*ocrx_word""", RegexOption.IGNORE_CASE).containsMatchIn(attrs)) return@mapNotNull null
            val bbox = Regex("""\bbbox\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)""").find(attrs) ?: return@mapNotNull null
            val value = match.groupValues[2].replace(Regex("<[^>]+>"), "")
                .replace("&amp;", "&").replace("&quot;", "\"").replace("&#39;", "'")
                .replace("&lt;", "<").replace("&gt;", ">").trim()
            if (value.isBlank()) null else Word(
                value, bbox.groupValues[1].toInt(), bbox.groupValues[2].toInt(),
                bbox.groupValues[3].toInt(), bbox.groupValues[4].toInt()
            )
        }.toList()
        if (words.isEmpty()) return ""

        val top = words.minOf { it.y1 }
        val headers = words.filter {
            it.y1 <= top + 420 && it.text.matches(Regex("(?:[5-9]|1[01])"))
        }
        val sixthHeader = headers.filter { it.text == "6" }.minByOrNull { it.y1 } ?: return ""
        val leftHeader = headers.filter { it.cx < sixthHeader.cx }.maxByOrNull { it.cx }
        val rightHeader = headers.filter { it.cx > sixthHeader.cx }.minByOrNull { it.cx }
        val left = leftHeader?.let { (it.cx + sixthHeader.cx) / 2 } ?: words.minOf { it.x1 }
        val right = rightHeader?.let { (it.cx + sixthHeader.cx) / 2 } ?: words.maxOf { it.x2 }
        val width = (right - left).coerceAtLeast(1)
        // Keep only the sixth-grade column; the room/group cell is near its right edge.
        val roomColumnStart = left + (width * 0.77f).toInt()
        val tableWords = words.filter { it.cy > sixthHeader.cy && it.cx in left..right }
            .sortedWith(compareBy<Word> { it.cy }.thenBy { it.cx })
        if (tableWords.isEmpty()) return ""

        val heights = tableWords.map { (it.y2 - it.y1).coerceAtLeast(1) }.sorted()
        val tolerance = (heights[heights.size / 2] * 0.85f).toInt().coerceIn(14, 38)
        val rows = mutableListOf<MutableList<Word>>()
        tableWords.forEach { word ->
            val nearest = rows.minByOrNull { row ->
                kotlin.math.abs(row.map { it.cy }.average().toInt() - word.cy)
            }
            if (nearest == null ||
                kotlin.math.abs(nearest.map { it.cy }.average().toInt() - word.cy) > tolerance
            ) {
                rows.add(mutableListOf(word))
            } else {
                nearest.add(word)
            }
        }

        val output = mutableListOf<String>()
        rows.sortedBy { row -> row.map { it.cy }.average() }.forEach { row ->
            val ordered = row.sortedBy { it.cx }
            val rightWords = ordered.filter { it.cx >= roomColumnStart }
            var subgroup = ""
            var room = ""
            val consumed = mutableSetOf<Word>()

            rightWords.forEach { word ->
                val marker = Regex("(?i)^([мд])\\s*/?\\s*(\\d{1,3})?$").find(word.text)
                if (marker != null) {
                    subgroup = marker.groupValues[1].lowercase()
                    consumed.add(word)
                    room = marker.groupValues.getOrNull(2).orEmpty()
                    if (room.isBlank()) {
                        val followingNumber = rightWords.firstOrNull {
                            it.cx > word.cx && it.text.matches(Regex("\\d{1,3}"))
                        }
                        if (followingNumber != null) {
                            room = followingNumber.text
                            consumed.add(followingNumber)
                        }
                    }
                }
            }

            // Some OCR versions split "м/10" into "м", "/", and "10".
            if (subgroup.isBlank()) {
                val markerWord = rightWords.firstOrNull { it.text.equals("м", true) || it.text.equals("д", true) }
                if (markerWord != null) {
                    subgroup = markerWord.text.lowercase()
                    consumed.add(markerWord)
                    val number = rightWords.firstOrNull {
                        it.cx > markerWord.cx && it.text.matches(Regex("\\d{1,3}"))
                    }
                    if (number != null) {
                        room = number.text
                        consumed.add(number)
                    }
                    rightWords.filter { it.cx > markerWord.cx && it.text == "/" }.forEach { consumed.add(it) }
                }
            }
            if (subgroup == "д") return@forEach

            if (room.isBlank()) {
                val number = rightWords.lastOrNull { it.text.matches(Regex("\\d{1,3}")) }
                if (number != null) {
                    room = number.text
                    consumed.add(number)
                }
            }

            val subject = ordered.filter { word ->
                word.cx < roomColumnStart || (word !in consumed && word.cx < roomColumnStart + width * 0.08)
            }.joinToString(" ") { it.text }
                .replace(Regex("[^А-Яа-яЁёA-Za-z. -]"), " ")
                .replace(Regex("\\s+"), " ")
                .trim().trim('.', '-', ' ')
            if (subject.length >= 2) output.add("$subject | $room")
        }
        return output.joinToString("\n")
    }

'''
source = source[:start] + replacement + source[end:]
path.write_text(source, encoding="utf-8")
print("Installed sixth-grade table OCR: normal rows + M subgroup, D subgroup excluded, room read from same row.")


# Full-resolution camera capture, while keeping the existing gallery picker.
settings_path = Path("app/src/main/java/com/example/schoolwidget/SettingsActivity.kt")
source = settings_path.read_text(encoding="utf-8")

for line in ["import android.net.Uri", "import android.provider.MediaStore", "import androidx.core.content.FileProvider"]:
    if line not in source:
        anchor = "import android.content.Intent\n"
        if anchor not in source:
            raise SystemExit("Cannot find Kotlin import anchor")
        source = source.replace(anchor, anchor + line + "\n", 1)

if "private var cameraPhotoFile: File? = null" not in source:
    anchor = "    private val subjectFields = mutableListOf<EditText>()"
    if anchor not in source:
        raise SystemExit("Cannot find SettingsActivity field insertion point")
    source = source.replace(anchor, "    private var cameraPhotoFile: File? = null\n" + anchor, 1)

old_button = """        val photoImport = button("▧  Заполнить расписание по фото")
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
"""
new_button = """        val cameraImport = button("📷  Сфотографировать расписание")
        val cameraImportLp = LinearLayout.LayoutParams(-1, -2)
        cameraImportLp.topMargin = dp(12)
        lessonsCard.addView(cameraImport, cameraImportLp)
        cameraImport.setOnClickListener {
            try {
                val photo = File.createTempFile("schedule_camera_", ".jpg", cacheDir)
                cameraPhotoFile = photo
                val outputUri = FileProvider.getUriForFile(this, "$packageName.fileprovider", photo)
                val camera = Intent(MediaStore.ACTION_IMAGE_CAPTURE).apply {
                    putExtra(MediaStore.EXTRA_OUTPUT, outputUri)
                    addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                startActivityForResult(camera, 722)
            } catch (e: Exception) {
                Toast.makeText(this, "Не удалось открыть камеру: \${e.message}", Toast.LENGTH_LONG).show()
            }
        }
        val photoImport = button("▧  Выбрать фото из галереи")
        val photoImportLp = LinearLayout.LayoutParams(-1, -2)
        photoImportLp.topMargin = dp(8)
        lessonsCard.addView(photoImport, photoImportLp)
        photoImport.setOnClickListener {
            val picker = Intent(Intent.ACTION_GET_CONTENT).apply {
                type = "image/*"
                addCategory(Intent.CATEGORY_OPENABLE)
            }
            startActivityForResult(Intent.createChooser(picker, "Выбери фото расписания"), 721)
        }
"""
if old_button not in source:
    raise SystemExit("Existing photo import button block not found")
source = source.replace(old_button, new_button, 1)

old_guard = """        if (requestCode != 721 || resultCode != RESULT_OK || data?.data == null) return
        try {
            val bitmap = contentResolver.openInputStream(data.data!!)?.use {
                BitmapFactory.decodeStream(it)
            } ?: throw IllegalArgumentException("Could not decode image")
"""
new_guard = """        if ((requestCode != 721 && requestCode != 722) || resultCode != RESULT_OK) return
        try {
            val imageUri: Uri? = if (requestCode == 721) {
                data?.data
            } else {
                cameraPhotoFile?.let { FileProvider.getUriForFile(this, "$packageName.fileprovider", it) }
            }
            if (imageUri == null) throw IllegalArgumentException("Image URI is missing")
            val bitmap = contentResolver.openInputStream(imageUri)?.use {
                BitmapFactory.decodeStream(it)
            } ?: throw IllegalArgumentException("Could not decode image")
"""
if old_guard not in source:
    raise SystemExit("Existing image picker result handler not found")
source = source.replace(old_guard, new_guard, 1)
settings_path.write_text(source, encoding="utf-8")

manifest = Path("app/src/main/AndroidManifest.xml")
manifest_text = manifest.read_text(encoding="utf-8")
provider = """        <provider
            android:name="androidx.core.content.FileProvider"
            android:authorities="\${applicationId}.fileprovider"
            android:exported="false"
            android:grantUriPermissions="true">
            <meta-data
                android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/file_paths" />
        </provider>
"""
if "androidx.core.content.FileProvider" not in manifest_text:
    if "</application>" not in manifest_text:
        raise SystemExit("Cannot locate application end tag in AndroidManifest.xml")
    manifest_text = manifest_text.replace("</application>", provider + "    </application>", 1)
manifest.write_text(manifest_text, encoding="utf-8")

xml_dir = Path("app/src/main/res/xml")
xml_dir.mkdir(parents=True, exist_ok=True)
(xml_dir / "file_paths.xml").write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<paths xmlns:android="http://schemas.android.com/apk/res/android">\n'
    '    <cache-path name="camera_photos" path="." />\n'
    '</paths>\n',
    encoding="utf-8"
)
print("Added full-resolution camera capture with FileProvider; gallery picker remains available.")


# FileProvider is part of AndroidX Core; declare its artifact explicitly.
gradle_candidates = list(Path("app").glob("build.gradle")) + list(Path("app").glob("build.gradle.kts"))
if not gradle_candidates:
    raise SystemExit("Cannot find app Gradle file for AndroidX Core dependency")
gradle_file = gradle_candidates[0]
gradle_text = gradle_file.read_text(encoding="utf-8")
if "androidx.core:core" not in gradle_text:
    if "dependencies {" in gradle_text:
        gradle_text = gradle_text.replace(
            "dependencies {",
            'dependencies {\n    implementation("androidx.core:core:1.13.1")',
            1
        )
    elif "dependencies{" in gradle_text:
        gradle_text = gradle_text.replace(
            "dependencies{",
            'dependencies{\n    implementation("androidx.core:core:1.13.1")',
            1
        )
    else:
        raise SystemExit("Cannot safely add AndroidX Core: dependencies block not found")
    gradle_file.write_text(gradle_text, encoding="utf-8")
print("Verified AndroidX Core dependency for FileProvider.")
