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
marker = "Этап 5. Импорт расписания"
if marker in s:
    s = s[:s.index(marker)].rstrip() + "\\n"
widget.write_text(s)

print("Patched Russian OCR, Kotlin syntax, widget source boundary, and loading layout.")

# Rebuild the widget source from a clean Kotlin file. The generated archive may
# contain trailing Markdown/section delimiters that survive simple truncation.
widget.write_text("""package com.example.schedule.widget

import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.action.actionStartActivity
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Column
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.example.schedule.MainActivity
import com.example.schedule.data.ScheduleDatabase
import com.example.schedule.model.SchoolDay
import com.example.schedule.model.computeLessonStatus
import java.time.LocalDate
import java.time.LocalTime

class ScheduleWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val today = SchoolDay.fromDayOfWeek(LocalDate.now().dayOfWeek)
        val lessons = if (today != null) {
            ScheduleDatabase.getInstance(context).lessonDao()
                .getLessonsForDayOnce(today.dayOfWeek.value).map { it.toDomain() }
        } else emptyList()
        val status = computeLessonStatus(lessons, LocalTime.now())
        provideContent {
            WidgetContent(
                dayLabel = today?.shortTitle ?: "Выходной",
                headline = status.statusHeadline,
                currentSubject = status.currentLesson?.subject,
                currentRoom = status.currentLesson?.room,
                endTime = status.currentLesson?.endTime,
                nextSubject = status.nextLesson?.subject,
                nextStart = status.nextLesson?.startTime,
                finished = status.allClassesFinished
            )
        }
    }
}

@Composable
private fun WidgetContent(
    dayLabel: String,
    headline: String,
    currentSubject: String?,
    currentRoom: String?,
    endTime: String?,
    nextSubject: String?,
    nextStart: String?,
    finished: Boolean
) {
    val bgColor = ColorProvider(Color(0xE60B121D))
    val cyan = ColorProvider(Color(0xFF22D3EE))
    val white = ColorProvider(Color(0xFFF8FAFC))
    val muted = ColorProvider(Color(0xFF94A3B8))
    Column(
        modifier = GlanceModifier.fillMaxSize().background(bgColor)
            .clickable(actionStartActivity<MainActivity>()).padding(14.dp),
        verticalAlignment = Alignment.Vertical.Top
    ) {
        Row(
            modifier = GlanceModifier.fillMaxWidth(),
            verticalAlignment = Alignment.Vertical.CenterVertically
        ) {
            Text(text = headline.uppercase(),
                style = TextStyle(color = cyan, fontSize = 11.sp, fontWeight = FontWeight.Bold))
            Spacer(modifier = GlanceModifier.width(8.dp))
            Text(text = "• $dayLabel", style = TextStyle(color = muted, fontSize = 11.sp))
        }
        Spacer(modifier = GlanceModifier.height(6.dp))
        if (currentSubject != null) {
            Text(text = currentSubject,
                style = TextStyle(color = white, fontSize = 18.sp, fontWeight = FontWeight.Bold),
                maxLines = 1)
            Spacer(modifier = GlanceModifier.height(4.dp))
            Text(text = "Каб. ${currentRoom ?: "—"}  •  До ${endTime ?: "—"}",
                style = TextStyle(color = cyan, fontSize = 13.sp, fontWeight = FontWeight.Medium))
        } else {
            Text(text = if (finished) "Уроки завершены" else "Перемена / ожидание",
                style = TextStyle(color = white, fontSize = 16.sp, fontWeight = FontWeight.Bold))
        }
        Spacer(modifier = GlanceModifier.height(8.dp))
        Text(
            text = if (nextSubject != null) "Далее: $nextSubject (${nextStart ?: ""})"
                else "Следующих уроков нет",
            style = TextStyle(color = muted, fontSize = 12.sp),
            maxLines = 1
        )
    }
}

class ScheduleWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = ScheduleWidget()
}
""")


# Ensure the OCR import screen has the Material 3 TextButton import.
ocr_screen = root / "app/src/main/java/com/example/schedule/ui/screens/OcrImportScreen.kt"
s = ocr_screen.read_text()
required_import = "import androidx.compose.material3.TextButton"
if required_import not in s:
    package_start = s.find("package ")
    package_end = s.find("\n", package_start)
    if package_start < 0 or package_end < 0:
        raise SystemExit("Could not locate package declaration in OcrImportScreen.kt")
    s = s[:package_end + 1] + required_import + "\n" + s[package_end + 1:]
ocr_screen.write_text(s)

# Reference redesign: compact two-column winter timetable widget.
widget.write_text("""package com.example.schedule.widget
import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.action.actionStartActivity
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Column
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.defaultWeight
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.example.schedule.MainActivity
import com.example.schedule.data.ScheduleDatabase
import com.example.schedule.model.LessonItem
import com.example.schedule.model.SchoolDay
import com.example.schedule.model.computeLessonStatus
import java.time.LocalDate
import java.time.LocalTime

private val Navy = ColorProvider(Color(0xFF10213B))
private val NavyLight = ColorProvider(Color(0xFF193653))
private val White = ColorProvider(Color(0xFFF4F7FC))
private val Muted = ColorProvider(Color(0xFFC0CCDA))
private val Orange = ColorProvider(Color(0xFFFFB36B))
private val OrangeSoft = ColorProvider(Color(0x55FFB36B))
private val Snow = ColorProvider(Color(0xFFB8D7E8))

class ScheduleWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val today = SchoolDay.fromDayOfWeek(LocalDate.now().dayOfWeek)
        val lessons = if (today != null) {
            ScheduleDatabase.getInstance(context).lessonDao()
                .getLessonsForDayOnce(today.dayOfWeek.value)
                .map { it.toDomain() }
                .sortedWith(compareBy<LessonItem>({ it.orderIndex }, { it.startTime }))
        } else emptyList()
        val status = computeLessonStatus(lessons, LocalTime.now())
        val current = status.currentLesson
        val currentIndex = lessons.indexOfFirst { current != null && it.id == current.id }
        val remaining = status.remainingFormatted ?: "--:--"
        provideContent {
            WinterScheduleWidgetContent(
                dayLabel = today?.shortTitle ?: "Выходной",
                lessons = lessons,
                currentIndex = currentIndex,
                currentSubject = current?.subject,
                currentRoom = current?.room,
                remaining = remaining,
                nextSubject = status.nextLesson?.subject,
                nextRoom = status.nextLesson?.room,
                nextStart = status.nextLesson?.startTime
            )
        }
    }
}

@Composable
private fun WinterScheduleWidgetContent(
    dayLabel: String,
    lessons: List<LessonItem>,
    currentIndex: Int,
    currentSubject: String?,
    currentRoom: String?,
    remaining: String,
    nextSubject: String?,
    nextRoom: String?,
    nextStart: String?
) {
    Column(
        modifier = GlanceModifier.fillMaxSize().background(Navy)
            .clickable(actionStartActivity<MainActivity>()).padding(12.dp)
    ) {
        Row(modifier = GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.Vertical.CenterVertically) {
            Text(
                text = if (currentIndex >= 0) "УРОК " + (currentIndex + 1) else dayLabel.uppercase(),
                style = TextStyle(color = Navy, fontSize = 11.sp, fontWeight = FontWeight.Bold),
                modifier = GlanceModifier.background(Orange).padding(horizontal = 10.dp, vertical = 5.dp)
            )
            Spacer(modifier = GlanceModifier.defaultWeight())
            Text(
                text = if (currentIndex >= 0) "ДО " + (lessons.getOrNull(currentIndex)?.endTime ?: "") else dayLabel,
                style = TextStyle(color = Muted, fontSize = 11.sp)
            )
        }
        Spacer(modifier = GlanceModifier.height(8.dp))
        Row(modifier = GlanceModifier.fillMaxWidth().defaultWeight(), verticalAlignment = Alignment.Vertical.Top) {
            Column(modifier = GlanceModifier.defaultWeight()) {
                Text(text = currentSubject ?: "Уроки завершены",
                    style = TextStyle(color = White, fontSize = 21.sp, fontWeight = FontWeight.Bold), maxLines = 2)
                Spacer(modifier = GlanceModifier.height(4.dp))
                Text(text = "♧ Каб. " + (currentRoom?.ifBlank { "—" } ?: "—"),
                    style = TextStyle(color = Orange, fontSize = 13.sp))
                Spacer(modifier = GlanceModifier.height(14.dp))
                Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                    Column(modifier = GlanceModifier.background(NavyLight).padding(9.dp),
                        horizontalAlignment = Alignment.Horizontal.CenterHorizontally) {
                        Text(text = remaining, style = TextStyle(color = Orange, fontSize = 15.sp, fontWeight = FontWeight.Bold))
                    }
                    Spacer(modifier = GlanceModifier.width(8.dp))
                    Column {
                        Text(text = "Далее · " + (nextRoom ?: "—"), style = TextStyle(color = Muted, fontSize = 11.sp))
                        Text(text = nextSubject ?: "Нет уроков",
                            style = TextStyle(color = White, fontSize = 13.sp, fontWeight = FontWeight.Bold), maxLines = 2)
                    }
                }
            }
            Spacer(modifier = GlanceModifier.width(10.dp))
            Column(modifier = GlanceModifier.defaultWeight()) {
                lessons.take(7).forEachIndexed { index, lesson ->
                    val active = index == currentIndex
                    Row(modifier = GlanceModifier.fillMaxWidth()
                        .background(if (active) OrangeSoft else Navy)
                        .padding(horizontal = 5.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.Vertical.CenterVertically) {
                        Text(text = (index + 1).toString(),
                            style = TextStyle(color = if (active) Orange else White, fontSize = 12.sp, fontWeight = FontWeight.Bold))
                        Spacer(modifier = GlanceModifier.width(7.dp))
                        Text(text = lesson.subject, modifier = GlanceModifier.defaultWeight(),
                            style = TextStyle(color = if (active) Orange else White, fontSize = 12.sp,
                                fontWeight = if (active) FontWeight.Bold else FontWeight.Normal), maxLines = 1)
                        Spacer(modifier = GlanceModifier.width(5.dp))
                        Text(text = lesson.room.ifBlank { "—" },
                            style = TextStyle(color = if (active) Orange else Muted, fontSize = 11.sp))
                    }
                }
            }
        }
        Spacer(modifier = GlanceModifier.height(5.dp))
        Row(modifier = GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.Vertical.CenterVertically) {
            Text(text = "❄  ♟", style = TextStyle(color = Snow, fontSize = 15.sp))
            Spacer(modifier = GlanceModifier.defaultWeight())
            Text(text = "⌂  ☃  ♧  ✦", style = TextStyle(color = Snow, fontSize = 15.sp))
        }
    }
}

class ScheduleWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = ScheduleWidget()
}
""")
