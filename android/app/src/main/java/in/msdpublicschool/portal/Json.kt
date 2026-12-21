package `in`.msdpublicschool.portal

/**
 * Minimal pure-Kotlin JSON parser/serializer.
 *
 * Why not org.json (built into Android)? The android.jar org.json classes are
 * stubs that throw in JVM unit tests, and no org.json artifact exists in the
 * offline local Maven repo, so payload parsing could not be unit-tested.
 * This small parser has no dependencies, runs identically on device and in
 * unit tests, and covers exactly the JSON the M3 API contract uses.
 *
 * Parsed values: Map<String, Any?> / List<Any?> / String / Double / Boolean / null.
 */
object Json {

    fun parse(text: String): Any? {
        val p = Parser(text)
        p.skipWs()
        val value = p.readValue()
        p.skipWs()
        require(p.atEnd()) { "Trailing characters after JSON value at ${p.pos}" }
        return value
    }

    fun parseObject(text: String): Map<String, Any?> {
        val value = parse(text)
        @Suppress("UNCHECKED_CAST")
        return value as? Map<String, Any?>
            ?: throw IllegalArgumentException("Expected a JSON object")
    }

    fun stringify(value: Any?): String {
        val sb = StringBuilder()
        writeValue(sb, value)
        return sb.toString()
    }

    private fun writeValue(sb: StringBuilder, value: Any?) {
        when (value) {
            null -> sb.append("null")
            is String -> writeString(sb, value)
            is Boolean -> sb.append(if (value) "true" else "false")
            is Int, is Long -> sb.append(value.toString())
            is Double -> {
                require(value.isFinite()) { "Cannot serialise non-finite number" }
                if (value == value.toLong().toDouble()) sb.append(value.toLong().toString())
                else sb.append(value.toString())
            }
            is Float -> writeValue(sb, value.toDouble())
            is Map<*, *> -> {
                sb.append('{')
                var first = true
                for ((k, v) in value) {
                    if (!first) sb.append(',')
                    first = false
                    writeString(sb, k.toString())
                    sb.append(':')
                    writeValue(sb, v)
                }
                sb.append('}')
            }
            is List<*> -> {
                sb.append('[')
                value.forEachIndexed { i, v ->
                    if (i > 0) sb.append(',')
                    writeValue(sb, v)
                }
                sb.append(']')
            }
            else -> throw IllegalArgumentException("Cannot serialise ${value.javaClass.name}")
        }
    }

    private fun writeString(sb: StringBuilder, s: String) {
        sb.append('"')
        for (c in s) {
            when (c) {
                '"' -> sb.append("\\\"")
                '\\' -> sb.append("\\\\")
                '\n' -> sb.append("\\n")
                '\r' -> sb.append("\\r")
                '\t' -> sb.append("\\t")
                '\b' -> sb.append("\\b")
                '\u000C' -> sb.append("\\f")
                else -> if (c < ' ') sb.append("\\u%04x".format(c.code)) else sb.append(c)
            }
        }
        sb.append('"')
    }

    private class Parser(private val text: String) {
        var pos = 0
        fun atEnd() = pos >= text.length
        fun skipWs() { while (pos < text.length && text[pos] in " \t\n\r") pos++ }

        fun readValue(): Any? {
            if (atEnd()) fail("Unexpected end of JSON")
            return when (val c = text[pos]) {
                '{' -> readObject()
                '[' -> readArray()
                '"' -> readString()
                't' -> { expect("true"); true }
                'f' -> { expect("false"); false }
                'n' -> { expect("null"); null }
                else -> if (c == '-' || c.isDigit()) readNumber() else fail("Unexpected character '$c'")
            }
        }

        private fun fail(msg: String): Nothing =
            throw IllegalArgumentException("$msg at position $pos")

        private fun expect(literal: String) {
            if (!text.startsWith(literal, pos)) fail("Expected '$literal'")
            pos += literal.length
        }

        private fun readObject(): Map<String, Any?> {
            pos++ // {
            val map = LinkedHashMap<String, Any?>()
            skipWs()
            if (!atEnd() && text[pos] == '}') { pos++; return map }
            while (true) {
                skipWs()
                if (atEnd() || text[pos] != '"') fail("Expected object key")
                val key = readString()
                skipWs()
                if (atEnd() || text[pos] != ':') fail("Expected ':' after object key")
                pos++
                skipWs()
                map[key] = readValue()
                skipWs()
                if (atEnd()) fail("Unterminated object")
                when (text[pos]) {
                    ',' -> pos++
                    '}' -> { pos++; return map }
                    else -> fail("Expected ',' or '}' in object")
                }
            }
        }

        private fun readArray(): List<Any?> {
            pos++ // [
            val list = mutableListOf<Any?>()
            skipWs()
            if (!atEnd() && text[pos] == ']') { pos++; return list }
            while (true) {
                skipWs()
                list.add(readValue())
                skipWs()
                if (atEnd()) fail("Unterminated array")
                when (text[pos]) {
                    ',' -> pos++
                    ']' -> { pos++; return list }
                    else -> fail("Expected ',' or ']' in array")
                }
            }
        }

        private fun readString(): String {
            pos++ // opening quote
            val sb = StringBuilder()
            while (true) {
                if (atEnd()) fail("Unterminated string")
                val c = text[pos++]
                when (c) {
                    '"' -> return sb.toString()
                    '\\' -> {
                        if (atEnd()) fail("Unterminated escape")
                        when (val e = text[pos++]) {
                            '"' -> sb.append('"')
                            '\\' -> sb.append('\\')
                            '/' -> sb.append('/')
                            'b' -> sb.append('\b')
                            'f' -> sb.append('\u000C')
                            'n' -> sb.append('\n')
                            'r' -> sb.append('\r')
                            't' -> sb.append('\t')
                            'u' -> {
                                if (pos + 4 > text.length) fail("Bad unicode escape")
                                val hex = text.substring(pos, pos + 4)
                                pos += 4
                                val code = hex.toIntOrNull(16) ?: fail("Bad unicode escape")
                                // Combine surrogate pairs when present.
                                if (code in 0xD800..0xDBFF && text.startsWith("\\u", pos) && pos + 6 <= text.length) {
                                    val low = text.substring(pos + 2, pos + 6).toIntOrNull(16)
                                    if (low != null && low in 0xDC00..0xDFFF) {
                                        pos += 6
                                        sb.appendCodePoint(0x10000 + ((code - 0xD800) shl 10) + (low - 0xDC00))
                                    } else sb.append(code.toChar())
                                } else sb.append(code.toChar())
                            }
                            else -> fail("Bad escape '\\$e'")
                        }
                    }
                    else -> sb.append(c)
                }
            }
        }

        private fun readNumber(): Double {
            val start = pos
            if (text[pos] == '-') pos++
            while (!atEnd() && text[pos].isDigit()) pos++
            if (!atEnd() && text[pos] == '.') {
                pos++
                while (!atEnd() && text[pos].isDigit()) pos++
            }
            if (!atEnd() && (text[pos] == 'e' || text[pos] == 'E')) {
                pos++
                if (!atEnd() && (text[pos] == '+' || text[pos] == '-')) pos++
                while (!atEnd() && text[pos].isDigit()) pos++
            }
            return text.substring(start, pos).toDoubleOrNull() ?: fail("Bad number")
        }
    }
}

// ---- Typed accessors over parsed JSON (defensive: wrong/missing type -> null/default) ----

@Suppress("UNCHECKED_CAST")
fun Any?.asObj(): Map<String, Any?>? = this as? Map<String, Any?>

fun Any?.asList(): List<Any?> = (this as? List<*>) ?: emptyList()

fun Map<String, Any?>.str(key: String): String? = this[key] as? String
fun Map<String, Any?>.strOr(key: String, default: String = ""): String = str(key) ?: default
fun Map<String, Any?>.int(key: String): Int? = (this[key] as? Number)?.toInt()
fun Map<String, Any?>.intOr(key: String, default: Int = 0): Int = int(key) ?: default
/** Money arrives as integer paise (M5); Long so large totals never truncate. */
fun Map<String, Any?>.long(key: String): Long? = (this[key] as? Number)?.toLong()
fun Map<String, Any?>.longOr(key: String, default: Long = 0L): Long = long(key) ?: default
fun Map<String, Any?>.double(key: String): Double? = (this[key] as? Number)?.toDouble()
fun Map<String, Any?>.bool(key: String): Boolean = this[key] as? Boolean ?: false
fun Map<String, Any?>.obj(key: String): Map<String, Any?>? = this[key].asObj()
fun Map<String, Any?>.arr(key: String): List<Any?> = this[key].asList()
fun Map<String, Any?>.strList(key: String): List<String> = arr(key).mapNotNull { it as? String }
