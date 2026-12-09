"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Bell, Check, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface NotificationItem {
  id: number;
  title: string;
  body: string;
  category: string;
  link: string;
  is_read: boolean;
  created_at: string;
}

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unread, setUnread] = useState(0);

  const load = () => {
    apiFetch<{ unread_count: number; items: NotificationItem[] }>("/api/notifications").then((res) => {
      setItems(res.items);
      setUnread(res.unread_count);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const refreshAlerts = async () => {
    await apiFetch("/api/notifications/generate-alerts", { method: "POST" });
    load();
  };

  const markRead = async (id: number) => {
    await apiFetch(`/api/notifications/${id}/read`, { method: "POST" });
    load();
  };

  return (
    <div className="space-y-5 max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Bell className="w-5 h-5 text-blue-600" /> Vacancy & Deadline Notifications ({unread} unread)
          </h1>
          <p className="text-xs text-slate-500">
            Alerts from followed companies with verified openings and upcoming CRM deadlines.
          </p>
        </div>
        <button
          onClick={refreshAlerts}
          className="px-3 py-2 rounded-lg bg-blue-600 text-white text-xs font-medium inline-flex items-center gap-1.5 hover:bg-blue-700"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Check New Alerts
        </button>
      </div>

      {items.length === 0 ? (
        <div className="bg-white p-6 rounded-xl border border-slate-200 text-xs text-slate-500">
          No notifications yet. Follow companies in the{" "}
          <Link href="/companies" className="text-blue-600 hover:underline">Company Explorer</Link> or click Check New Alerts.
        </div>
      ) : (
        <div className="space-y-2.5">
          {items.map((n) => (
            <div
              key={n.id}
              className={`p-4 rounded-xl border flex items-start justify-between gap-3 ${
                n.is_read ? "bg-white border-slate-200" : "bg-blue-50/50 border-blue-200"
              }`}
            >
              <div className="space-y-1">
                <div className="font-semibold text-sm">{n.title}</div>
                <p className="text-xs text-slate-600">{n.body}</p>
                <Link href={n.link || "/opportunities"} className="text-xs text-blue-600 hover:underline inline-block">
                  View details
                </Link>
              </div>
              {!n.is_read && (
                <button
                  onClick={() => markRead(n.id)}
                  className="px-2.5 py-1 rounded border border-slate-200 bg-white text-xs inline-flex items-center gap-1 hover:bg-slate-50"
                >
                  <Check className="w-3 h-3" /> Read
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
