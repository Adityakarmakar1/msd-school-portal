# M6 release rules. The app uses no reflection-based serialization
# (manual JSON in Json.kt), so no model keep-rules are needed.
# Keep file/line info for readable crash reports.
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
