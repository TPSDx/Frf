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

# Rebuild the widget from the original Scriptable reference layout.
widget.write_text("""package com.example.schedule.widget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Shader
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color as ComposeColor
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.action.actionStartActivity
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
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

private val WWhite = ColorProvider(ComposeColor(0xFFF7F8FC))
private val WMuted = ColorProvider(ComposeColor(0xFFC7D0DE))
private val WOrange = ColorProvider(ComposeColor(0xFFFFB36B))
private val WOrangeBg = ColorProvider(ComposeColor(0xFFFFB36B))

private fun winterCardArt(): Bitmap {
    val w = 640; val h = 300
    val b = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
    val c = Canvas(b); val p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.shader = LinearGradient(0f, 0f, 0f, h.toFloat(),
        intArrayOf(Color.rgb(9, 17, 34), Color.rgb(17, 39, 65), Color.rgb(38, 78, 101)),
        floatArrayOf(0f, .68f, 1f), Shader.TileMode.CLAMP)
    c.drawRoundRect(RectF(0f, 0f, w.toFloat(), h.toFloat()), 42f, 42f, p); p.shader = null
    p.color = Color.argb(28, 255, 255, 255); p.style = Paint.Style.STROKE; p.strokeWidth = 2f
    c.drawRoundRect(RectF(2f, 2f, 638f, 298f), 40f, 40f, p); p.style = Paint.Style.FILL
    p.shader = LinearGradient(0f, 220f, 0f, 300f,
        intArrayOf(Color.TRANSPARENT, Color.argb(65, 155, 207, 231), Color.argb(115, 211, 235, 246)),
        null, Shader.TileMode.CLAMP)
    c.drawRect(0f, 215f, 640f, 300f, p); p.shader = null
    val snow = Path(); snow.moveTo(0f, 262f)
    for (x in 0..640 step 5) snow.lineTo(x.toFloat(), 250f + 9f * kotlin.math.abs(kotlin.math.sin(x * .035)).toFloat())
    snow.lineTo(640f, 300f); snow.lineTo(0f, 300f); snow.close()
    p.color = Color.argb(155, 193, 224, 240); c.drawPath(snow, p)
    p.color = Color.argb(50, 193, 226, 242)
    for (x in 0..640 step 14) {
        val ht = 12f + 14f * kotlin.math.abs(kotlin.math.sin(x * .08)).toFloat()
        val t = Path(); t.moveTo(x.toFloat(), 255f - ht); t.lineTo(x + 9f, 261f); t.lineTo(x - 9f, 261f); t.close()
        c.drawPath(t, p)
    }
    fun stroke(col: Int, sw: Float, vararg pts: Float) {
        p.color = col; p.style = Paint.Style.STROKE; p.strokeWidth = sw; p.strokeCap = Paint.Cap.ROUND
        for (i in 0 until pts.size - 2 step 2) c.drawLine(pts[i], pts[i+1], pts[i+2], pts[i+3], p)
        p.style = Paint.Style.FILL
    }
    // Gingerbread, igloo, snowman, evergreen and campfire along the snow bank.
    p.color = Color.rgb(197, 137, 88); c.drawCircle(83f, 246f, 8f, p)
    stroke(Color.rgb(255, 225, 184), 4f, 83f, 255f, 83f, 279f, 70f, 269f, 83f, 265f, 96f, 269f, 77f, 280f, 89f, 280f)
    p.color = Color.rgb(117, 166, 197); c.drawArc(RectF(270f, 239f, 340f, 301f), 180f, 180f, true, p)
    stroke(Color.rgb(226, 241, 249), 3f, 270f, 270f, 340f, 270f, 293f, 270f, 293f, 291f)
    p.color = Color.rgb(222, 238, 248); c.drawCircle(382f, 273f, 15f, p); c.drawCircle(382f, 250f, 10f, p)
    stroke(Color.rgb(30, 48, 69), 3f, 375f, 247f, 389f, 247f)
    p.color = Color.rgb(54, 117, 101)
    val tree = Path(); tree.moveTo(555f, 226f); tree.lineTo(538f, 259f); tree.lineTo(547f, 257f)
    tree.lineTo(531f, 280f); tree.lineTo(579f, 280f); tree.lineTo(563f, 257f); tree.lineTo(572f, 259f); tree.close()
    c.drawPath(tree, p); stroke(Color.rgb(224, 242, 222), 3f, 555f, 226f, 555f, 285f)
    p.color = Color.rgb(255, 135, 77)
    val fire = Path(); fire.moveTo(600f, 282f); fire.cubicTo(580f, 265f, 608f, 256f, 604f, 244f)
    fire.cubicTo(628f, 264f, 626f, 275f, 614f, 282f); fire.close(); c.drawPath(fire, p)
    p.color = Color.rgb(255, 232, 173); c.drawOval(RectF(604f, 270f, 614f, 282f), p)
    return b
}

private fun timerRingArt(): Bitmap {
    val b = Bitmap.createBitmap(120, 120, Bitmap.Config.ARGB_8888)
    val c = Canvas(b); val p = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE; strokeWidth = 8f; strokeCap = Paint.Cap.ROUND
        color = Color.argb(75, 255, 255, 255)
    }
    c.drawArc(RectF(10f, 10f, 110f, 110f), 0f, 360f, false, p)
    p.color = Color.rgb(255, 177, 112); c.drawArc(RectF(10f, 10f, 110f, 110f), -90f, 255f, false, p)
    return b
}

class ScheduleWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val today = SchoolDay.fromDayOfWeek(LocalDate.now().dayOfWeek)
        val lessons = if (today != null) ScheduleDatabase.getInstance(context).lessonDao()
            .getLessonsForDayOnce(today.dayOfWeek.value).map { it.toDomain() } else emptyList()
        val state = computeLessonStatus(lessons, LocalTime.now())
        val current = state.currentLesson
        val next = state.nextLesson
        val currentIndex = lessons.indexOf(current)
        val rows = lessons.take(6).mapIndexed { i, lesson ->
            listOf((i + 1).toString(), lesson.subject, lesson.room ?: "—", (i == currentIndex).toString())
        }
        val card = ImageProvider(winterCardArt())
        val ring = ImageProvider(timerRingArt())
        provideContent {
            Box(modifier = GlanceModifier.fillMaxSize().clickable(actionStartActivity<MainActivity>())) {
                Image(provider = card, contentDescription = null, modifier = GlanceModifier.fillMaxSize())
                Row(modifier = GlanceModifier.fillMaxSize().padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 38.dp),
                    verticalAlignment = Alignment.Vertical.CenterVertically) {
                    Column(modifier = GlanceModifier.width(142.dp)) {
                        Text(text = if (current != null) "УРОК " + (currentIndex + 1) else "РАСПИСАНИЕ",
                            modifier = GlanceModifier.background(WOrangeBg).padding(horizontal = 8.dp, vertical = 3.dp),
                            style = TextStyle(color = ColorProvider(ComposeColor(0xFF172845)), fontSize = 11.sp, fontWeight = FontWeight.Bold))
                        Spacer(modifier = GlanceModifier.height(5.dp))
                        Text(text = current?.subject ?: "Уроки завершены",
                            style = TextStyle(color = WWhite, fontSize = 21.sp, fontWeight = FontWeight.Bold), maxLines = 2)
                        Text(text = "⌖ Каб. " + (current?.room ?: "—"),
                            style = TextStyle(color = WMuted, fontSize = 13.sp), maxLines = 1)
                        Spacer(modifier = GlanceModifier.height(10.dp))
                        Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                            Box(modifier = GlanceModifier.width(48.dp).height(48.dp)) {
                                Image(provider = ring, contentDescription = "Круговой индикатор", modifier = GlanceModifier.fillMaxSize())
                                Text(text = LocalTime.now().toString().take(5),
                                    style = TextStyle(color = WWhite, fontSize = 10.sp, fontWeight = FontWeight.Bold))
                            }
                            Spacer(modifier = GlanceModifier.width(7.dp))
                            Column {
                                Text(text = if (current?.endTime != null) "до " + current.endTime else "Далее · " + (next?.room ?: "—"),
                                    style = TextStyle(color = WMuted, fontSize = 11.sp))
                                Text(text = next?.subject ?: "Домой",
                                    style = TextStyle(color = WWhite, fontSize = 13.sp, fontWeight = FontWeight.Bold), maxLines = 1)
                            }
                        }
                    }
                    Spacer(modifier = GlanceModifier.width(12.dp))
                    Column(modifier = GlanceModifier.width(146.dp)) {
                        Text(text = "ДО " + (current?.endTime ?: "—"),
                            style = TextStyle(color = WMuted, fontSize = 11.sp, fontWeight = FontWeight.Bold))
                        Spacer(modifier = GlanceModifier.height(5.dp))
                        rows.forEach { row ->
                            val active = row[3] == "true"
                            Row(modifier = GlanceModifier.fillMaxWidth().padding(vertical = 2.dp),
                                verticalAlignment = Alignment.Vertical.CenterVertically) {
                                Text(text = row[0], style = TextStyle(color = if (active) WOrange else WWhite,
                                    fontSize = 11.sp, fontWeight = if (active) FontWeight.Bold else FontWeight.Normal))
                                Spacer(modifier = GlanceModifier.width(7.dp))
                                Text(text = row[1], style = TextStyle(color = if (active) WOrange else WWhite,
                                    fontSize = 11.sp, fontWeight = if (active) FontWeight.Bold else FontWeight.Normal), maxLines = 1)
                                Spacer(modifier = GlanceModifier.width(4.dp))
                                Text(text = row[2], style = TextStyle(color = if (active) WOrange else WMuted,
                                    fontSize = 11.sp, fontWeight = if (active) FontWeight.Bold else FontWeight.Normal))
                            }
                        }
                    }
                }
            }
        }
    }
}

class ScheduleWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = ScheduleWidget()
}
""")
