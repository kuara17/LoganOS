"""Instrument only the verified disposable CI extraction for the API 26 investigation."""
import sys
from pathlib import Path

project = Path(sys.argv[1])
ui_path = project / 'app/src/main/java/com/dcui/loganos/ui/screens'
test_path = project / 'app/src/androidTest/java/com/dcui/loganos/ui/screens'

def instrument(file, replacements):
    source = file.read_text(encoding='utf-8')
    for before, after in replacements:
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    file.write_text(source, encoding='utf-8')

instrument(ui_path / 'MaintenanceServiceScreen.kt', [
    ("""    fun edit(next: ServiceForm) {
        form = next""", """    fun edit(next: ServiceForm) {
        android.util.Log.i("Api26Trace", "form-edit dayBlank=${next.day.isBlank()} dateChanged=${form.day != next.day}")
        form = next"""),
    ("""        if (saving || pendingReview != review || writeBlock != null) return
        val day""", """        android.util.Log.i("Api26Trace", "save saving=$saving reviewMismatch=${pendingReview != review} writeBlock=$writeBlock dayBlank=${form.day.isBlank()}")
        if (saving || pendingReview != review || writeBlock != null) return
        val day"""),
    ("""            day == null -> feedback = ServiceVisitSaveResult.Invalid(ServiceVisitField.DAY)""",
     """            day == null -> {
                feedback = ServiceVisitSaveResult.Invalid(ServiceVisitField.DAY)
                android.util.Log.i("Api26Trace", "invalid-day assigned")
            }"""),
    ("""            scroll.scrollToItem(visible.lines.size + 2)""",
     """            val requested = visible.lines.size + 2
            android.util.Log.i("Api26Trace", "scroll begin requested=$requested first=${scroll.firstVisibleItemIndex} feedback=$renderedFeedback")
            try {
                scroll.scrollToItem(requested)
            } finally {
                android.util.Log.i("Api26Trace", "scroll end visible=${scroll.layoutInfo.visibleItemsInfo.map { it.index }} first=${scroll.firstVisibleItemIndex}")
            }"""),
])

instrument(ui_path / 'MaintenanceUi.kt', [
    ("""        if (focused && keyboardHeight > 0) focusVisibility.bringIntoView()""",
     """        if (focused && keyboardHeight > 0) {
            android.util.Log.i("Api26Trace", "IME scroll begin tag=$tag height=$keyboardHeight")
            try {
                focusVisibility.bringIntoView()
            } finally {
                android.util.Log.i("Api26Trace", "IME scroll end tag=$tag height=$keyboardHeight")
            }
        }"""),
])

instrument(test_path / 'MaintenanceServiceScreenTest.kt', [
    ("""            compose.onNodeWithTag("service-save").performSemanticsAction(SemanticsActions.OnClick) {
                assertTrue(it())
            }
            val feedback""", """            val touch = InstrumentationRegistry.getArguments().getString("api26PhysicalTouch") == "true"
            android.util.Log.i("Api26Trace", "test submit tag=$tag blank=${value.isEmpty()} physicalTouch=$touch")
            if (touch) {
                compose.onNodeWithTag("service-save").performClick()
            } else {
                compose.onNodeWithTag("service-save").performSemanticsAction(SemanticsActions.OnClick) { assertTrue(it()) }
            }
            val feedback"""),
    ("""            compose.waitUntil(8_000) {
                compose.onAllNodes(feedback, useUnmergedTree = true).fetchSemanticsNodes().size == 1
            }
            assertEquals(before, db.m9ServiceSnapshot())""", """            try {
                compose.waitUntil(8_000) {
                    compose.onAllNodes(feedback, useUnmergedTree = true).fetchSemanticsNodes().size == 1
                }
                android.util.Log.i("Api26Trace", "test matched tag=$tag blank=${value.isEmpty()}")
            } catch (failure: androidx.compose.ui.test.ComposeTimeoutException) {
                val tagCount = compose.onAllNodes(hasTestTag("service-feedback"), useUnmergedTree = true).fetchSemanticsNodes().size
                val textCount = compose.onAllNodes(hasText(message, substring = true), useUnmergedTree = true).fetchSemanticsNodes().size
                android.util.Log.i("Api26Trace", "test timeout tag=$tag blank=${value.isEmpty()} feedbackNodes=$tagCount textNodes=$textCount")
                throw failure
            }
            assertEquals(before, db.m9ServiceSnapshot())"""),
])
