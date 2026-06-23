import { createApi } from "@reduxjs/toolkit/query/react";
import { axiosBaseQuery } from "./baseQuery";
import type { Alert, AlertListResponse, AlertStats } from "@/types";

interface AlertFilters {
  account_id?: string;
  severity?: string;
  status?: string;
  alert_type?: string;
  assigned_to?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  page_size?: number;
  sort_by?: string;
  sort_order?: string;
}

export const alertsApi = createApi({
  reducerPath: "alertsApi",
  baseQuery: axiosBaseQuery(),
  tagTypes: ["Alert"],
  endpoints: (build) => ({
    listAlerts: build.query<AlertListResponse, AlertFilters>({
      query: (params) => ({ url: "/alerts", method: "GET", params }),
      providesTags: ["Alert"],
    }),

    getAlert: build.query<Alert, string>({
      query: (id) => ({ url: `/alerts/${id}`, method: "GET" }),
      providesTags: (_r, _e, id) => [{ type: "Alert", id }],
    }),

    getAlertStats: build.query<AlertStats, { account_id?: string }>({
      query: (params) => ({ url: "/alerts/stats", method: "GET", params }),
      providesTags: ["Alert"],
    }),

    updateAlert: build.mutation<Alert, { id: string; status?: string; notes?: string; severity?: string }>({
      query: ({ id, ...body }) => ({ url: `/alerts/${id}`, method: "PATCH", data: body }),
      invalidatesTags: ["Alert"],
    }),

    resolveAlert: build.mutation<Alert, { id: string; resolution_reason: string; notes?: string }>({
      query: ({ id, ...body }) => ({ url: `/alerts/${id}/resolve`, method: "POST", data: body }),
      invalidatesTags: ["Alert"],
    }),

    markFalsePositive: build.mutation<Alert, { id: string; notes?: string }>({
      query: ({ id, notes }) => ({
        url: `/alerts/${id}/false-positive`,
        method: "POST",
        params: notes ? { notes } : undefined,
      }),
      invalidatesTags: ["Alert"],
    }),

    assignAlert: build.mutation<Alert, { id: string; analyst_id: string }>({
      query: ({ id, analyst_id }) => ({
        url: `/alerts/${id}/assign`,
        method: "POST",
        data: { analyst_id },
      }),
      invalidatesTags: ["Alert"],
    }),
  }),
});

export const {
  useListAlertsQuery,
  useGetAlertQuery,
  useGetAlertStatsQuery,
  useUpdateAlertMutation,
  useResolveAlertMutation,
  useMarkFalsePositiveMutation,
  useAssignAlertMutation,
} = alertsApi;
