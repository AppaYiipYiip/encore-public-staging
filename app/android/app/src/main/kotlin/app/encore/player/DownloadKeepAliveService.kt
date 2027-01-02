package app.encore.player

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager

/**
 * Holds the process while a playlist is copied to the phone (N-40).
 *
 * A swipe from recents destroys the activity and, with no foreground service,
 * kills the process: the download manager lives in Dart and nothing else
 * starts the next file. This service is started while the app is in front,
 * stays after the task is removed (`stopWithTask=false`), and uses the same
 * notification id as the one download card so the person still sees one card.
 * The Dart isolate is kept by starting AudioService while the copy is held:
 * a swipe unbinds the activity, and a media service that was never started
 * (nothing ever played) is destroyed, which disposes the cached Flutter
 * engine. This service alone cannot run the manager.
 *
 * Android 15 caps a dataSync service at 6 hours per 24 hours: [onTimeout]
 * then lets the process go, and the copy resumes the next time the app is
 * opened, as it did before this service existed.
 */
class DownloadKeepAliveService : Service() {
    companion object {
        const val CARD_ID = 7410
        const val CHANNEL_ID = "downloads"
        const val ACTION_START = "app.encore.player.DOWNLOAD_KEEP_START"
        const val ACTION_STOP = "app.encore.player.DOWNLOAD_KEEP_STOP"

        fun start(context: Context) {
            val intent = Intent(context, DownloadKeepAliveService::class.java)
                .setAction(ACTION_START)
            if (Build.VERSION.SDK_INT >= 26) {
                context.startForegroundService(intent)
            } else {
                context.startService(intent)
            }
        }

        fun stop(context: Context) {
            context.stopService(Intent(context, DownloadKeepAliveService::class.java))
        }
    }

    private var wakeLock: PowerManager.WakeLock? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            release()
            stopSelf()
            return START_NOT_STICKY
        }
        startInForeground()
        holdCpu()
        // Not sticky: if the system still kills the process, restarting an
        // empty service would show a card with no download manager behind it.
        return START_NOT_STICKY
    }

    override fun onTimeout(startId: Int) {
        release()
        stopSelf()
    }

    override fun onTimeout(startId: Int, fgsType: Int) {
        release()
        stopSelf()
    }

    override fun onDestroy() {
        release()
        super.onDestroy()
    }

    private fun startInForeground() {
        ensureChannel()
        val notification = buildNotification()
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(
                CARD_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC,
            )
        } else {
            startForeground(CARD_ID, notification)
        }
    }

    private fun ensureChannel() {
        if (Build.VERSION.SDK_INT < 26) return
        val manager = getSystemService(NotificationManager::class.java)
        if (manager.getNotificationChannel(CHANNEL_ID) != null) return
        manager.createNotificationChannel(
            NotificationChannel(
                CHANNEL_ID,
                "Downloads",
                NotificationManager.IMPORTANCE_LOW,
            ).apply {
                description = "How far your downloads and imports have got."
                setSound(null, null)
                enableVibration(false)
                setShowBadge(false)
            },
        )
    }

    private fun buildNotification(): Notification {
        val launch = packageManager.getLaunchIntentForPackage(packageName)
        val pending = if (launch == null) {
            null
        } else {
            PendingIntent.getActivity(
                this,
                0,
                launch,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
        }
        val builder = if (Build.VERSION.SDK_INT >= 26) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        builder
            .setContentTitle("Downloading")
            .setContentText("Copying music to this phone")
            .setSmallIcon(R.drawable.ic_stat_encore)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setCategory(Notification.CATEGORY_PROGRESS)
            .setShowWhen(false)
        if (Build.VERSION.SDK_INT >= 16) {
            builder.setPriority(Notification.PRIORITY_LOW)
        }
        if (pending != null) builder.setContentIntent(pending)
        return builder.build()
    }

    private fun holdCpu() {
        if (wakeLock?.isHeld == true) return
        val power = getSystemService(PowerManager::class.java)
        wakeLock = power.newWakeLock(
            PowerManager.PARTIAL_WAKE_LOCK,
            "encore:download",
        ).apply {
            setReferenceCounted(false)
            acquire(6 * 60 * 60 * 1000L)
        }
    }

    private fun release() {
        try {
            if (wakeLock?.isHeld == true) wakeLock?.release()
        } catch (_: RuntimeException) {
        }
        wakeLock = null
        if (Build.VERSION.SDK_INT >= 24) {
            stopForeground(STOP_FOREGROUND_DETACH)
        } else {
            @Suppress("DEPRECATION")
            stopForeground(false)
        }
    }
}
