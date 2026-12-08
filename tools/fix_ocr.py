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
        val sixthHeader = words.filter {
            it.y1 <= top + 420 && (it.text == "6" || it.text.equals("б", true))
        }.minByOrNull { it.y1 } ?: return ""

        // The supplied photo is already cropped to the sixth-grade block:
        // use the complete table width below its "6" heading.
        val left = words.minOf { it.x1 }
        val right = words.maxOf { it.x2 }
        val width = (right - left).coerceAtLeast(1)
        val roomColumnStart = left + (width * 0.64f).toInt()
        val tableWords = words.filter { it.cy > sixthHeader.cy }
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
