package kr.nyng.trainseat;

import android.content.Intent;
import android.provider.CalendarContract;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * 폰 캘린더 앱의 "일정 추가" 화면을 내용이 채워진 상태로 연다.
 * 사용자가 저장을 눌러야 추가되므로 캘린더 권한이 필요 없다.
 * JS: Capacitor.Plugins.CalendarIntent.insert({title, begin, end, location, description})
 */
@CapacitorPlugin(name = "CalendarIntent")
public class CalendarIntentPlugin extends Plugin {
    @PluginMethod
    public void insert(PluginCall call) {
        Long begin = call.getLong("begin");
        Long end = call.getLong("end");
        if (begin == null || end == null) {
            call.reject("begin, end가 필요해요");
            return;
        }
        Intent i = new Intent(Intent.ACTION_INSERT)
            .setData(CalendarContract.Events.CONTENT_URI)
            .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, begin)
            .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, end)
            .putExtra(CalendarContract.Events.TITLE, call.getString("title", "기차"))
            .putExtra(CalendarContract.Events.EVENT_LOCATION, call.getString("location", ""))
            .putExtra(CalendarContract.Events.DESCRIPTION, call.getString("description", ""));
        try {
            getActivity().startActivity(i);
            call.resolve();
        } catch (Exception e) {
            call.reject("캘린더 앱을 찾지 못했어요", e);
        }
    }
}
