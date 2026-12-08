from pathlib import Path
import re

root = Path("project")
gradle = root / "app/build.gradle.kts"
s = gradle.read_text()
old = 'implementation("com.google.mlkit:text-recognition-cyrillic:16.0.0")'
if old not in s:
    raise SystemExit("Expected OCR dependency was not found")
s = s.replace(old, 'implementation("com.rmtheis:tess-two:9.1.0")')
gradle.write_text(s)

parser = root / "app/src/main/java/com/example/schedule/ocr/ScheduleOcrParser.kt"
s = parser.read_text()
s = s.replace("import android.graphics.Bitmap\n", "import android.content.Context\nimport android.graphics.Bitmap\nimport com.googlecode.tesseract.android.TessBaseAPI\nimport kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.withContext\nimport java.io.File\nimport java.io.FileOutputStream\n")
s = re.sub(r"import com\.google\.mlkit[^\n]*\n", "", s)
s = re.sub(r"import kotlinx\.coroutines\.tasks\.await\n", "", s)
start = s.index("    suspend fun recognizeBitmap(")
end = s.index("    fun parseTextToCandidates(", start)
replacement = """    suspend fun recognizeBitmap(context: Context, bitmap: Bitmap, defaultDayOfWeek: Int): OcrResult {
        return withContext(Dispatchers.IO) {
            var tess: TessBaseAPI? = null
            try {
                val dataDir = File(context.filesDir, "tesseract")
                val tessdataDir = File(dataDir, "tessdata")
                if (!tessdataDir.exists() && !tessdataDir.mkdirs()) {
                    return@withContext OcrResult.Error("Не удалось подготовить OCR.")
                }
                val trainedData = File(tessdataDir, "rus.traineddata")
                if (!trainedData.exists() || trainedData.length() == 0L) {
                    context.assets.open("tessdata/rus.traineddata").use { input ->
                        FileOutputStream(trainedData).use { output -> input.copyTo(output) }
                    }
                }
                tess = TessBaseAPI()
                if (!tess.init(dataDir.absolutePath, "rus")) {
                    return@withContext OcrResult.Error("Не удалось загрузить модель русского распознавания.")
                }
                tess.setImage(bitmap)
                val fullText = tess.getUTF8Text()?.trim().orEmpty()
                if (fullText.isBlank()) {
                    return@withContext OcrResult.Error("Текст на фото не найден. Попробуйте сделать снимок чётче при хорошем освещении.")
                }
                val candidates = parseTextToCandidates(fullText, defaultDayOfWeek)
                if (candidates.isEmpty()) {
                    return@withContext OcrResult.Error("Текст распознан, но строки уроков не выделены. Исправьте текст или добавьте уроки вручную.")
                }
                OcrResult.Success(rawText = fullText, candidates = candidates)
            } catch (e: Exception) {
                OcrResult.Error("Ошибка распознавания: ${e.localizedMessage ?: "неизвестная ошибка"}")
            } finally {
                tess?.end()
            }
        }
    }

"""
s = s[:start] + replacement + s[end:]
parser.write_text(s)

vm = root / "app/src/main/java/com/example/schedule/ui/vm/ScheduleViewModel.kt"
s = vm.read_text()
old_call = "ScheduleOcrParser.recognizeBitmap(bitmap, targetDay.dayOfWeek.value)"
if old_call not in s:
    raise SystemExit("Expected OCR call was not found in ViewModel")
s = s.replace(old_call, "ScheduleOcrParser.recognizeBitmap(getApplication<Application>().applicationContext, bitmap, targetDay.dayOfWeek.value)")
vm.write_text(s)

# Use an app-owned loading layout for the Glance widget instead of a potentially unavailable library resource.
widget_info = root / "app/src/main/res/xml/schedule_widget_info.xml"
s = widget_info.read_text().replace('@layout/glance_default_loading_layout', '@layout/schedule_widget_loading')
widget_info.write_text(s)
layout = root / "app/src/main/res/layout/schedule_widget_loading.xml"
layout.parent.mkdir(parents=True, exist_ok=True)
layout.write_text("""<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="#101722">
    <TextView
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:gravity="center"
        android:text="Расписание"
        android:textColor="#FFFFFF"
        android:textSize="14sp" />
</FrameLayout>
""")


# Fix Kotlin syntax and strip the next section's documentation accidentally appended
# to ScheduleWidget.kt in the generated source archive.
models = root / "app/src/main/java/com/example/schedule/model/LessonModels.kt"
s = models.read_text()
bad = 'idx == 0 ? "Уроки ещё не начались" : "Перемена"'
good = 'if (idx == 0) "Уроки ещё не начались" else "Перемена"'
if bad not in s:
    raise SystemExit("Expected invalid Kotlin ternary was not found in LessonModels.kt")
models.write_text(s.replace(bad, good))

widget = root / "app/src/main/java/com/example/schedule/widget/ScheduleWidget.kt"
s = widget.read_text()
marker = "\\nЭтап 5. Импорт расписания"
if marker in s:
    s = s.split(marker, 1)[0].rstrip() + "\\n"
widget.write_text(s)

print("Patched Russian OCR, Kotlin syntax, widget source boundary, and loading layout.")
