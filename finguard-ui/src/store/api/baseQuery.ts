/**
 * RTK Query base query built on our pre-configured axios instance.
 * Handles error shape normalization from the FinGuard API error envelope.
 */

import type { BaseQueryFn } from "@reduxjs/toolkit/query";
import type { AxiosRequestConfig, AxiosError } from "axios";
import apiClient from "@/lib/axios";

export function axiosBaseQuery(): BaseQueryFn<
  AxiosRequestConfig & { url: string },
  unknown,
  { status: number; message: string }
> {
  return async ({ url, method = "GET", data, params }) => {
    try {
      const result = await apiClient({ url, method, data, params });
      return { data: result.data };
    } catch (axiosError) {
      const err = axiosError as AxiosError<{
        error?: { message?: string };
      }>;
      return {
        error: {
          status: err.response?.status ?? 500,
          message:
            err.response?.data?.error?.message ??
            err.message ??
            "An error occurred",
        },
      };
    }
  };
}
