import { createApi } from "@reduxjs/toolkit/query/react";
import { axiosBaseQuery } from "./baseQuery";
import type {
  Transaction,
  TransactionListResponse,
  TransactionSummary,
  TransactionFilters,
} from "@/types";

export const transactionsApi = createApi({
  reducerPath: "transactionsApi",
  baseQuery: axiosBaseQuery(),
  tagTypes: ["Transaction"],
  endpoints: (build) => ({
    // List with filters
    listTransactions: build.query<TransactionListResponse, TransactionFilters>({
      query: (params) => ({ url: "/transactions", method: "GET", params }),
      providesTags: ["Transaction"],
    }),

    // Single transaction
    getTransaction: build.query<Transaction, string>({
      query: (id) => ({ url: `/transactions/${id}`, method: "GET" }),
      providesTags: (_r, _e, id) => [{ type: "Transaction", id }],
    }),

    // Summary analytics
    getTransactionSummary: build.query<TransactionSummary, { account_id?: string }>({
      query: (params) => ({ url: "/transactions/summary", method: "GET", params }),
      providesTags: ["Transaction"],
    }),

    // Create
    createTransaction: build.mutation<Transaction, Partial<Transaction>>({
      query: (body) => ({ url: "/transactions", method: "POST", data: body }),
      invalidatesTags: ["Transaction"],
    }),

    // Submit feedback
    submitFeedback: build.mutation<Transaction, { id: string; is_fraud: boolean; notes?: string }>({
      query: ({ id, ...body }) => ({
        url: `/transactions/${id}/feedback`,
        method: "POST",
        data: body,
      }),
      invalidatesTags: ["Transaction"],
    }),

    // On-demand score
    scoreTransaction: build.mutation<Transaction, string>({
      query: (id) => ({ url: `/transactions/${id}/score`, method: "POST" }),
      invalidatesTags: (_r, _e, id) => [{ type: "Transaction", id }],
    }),

    // Export (returns blob — use apiClient directly, not RTK Query)
    exportTransactions: build.query<string, { format: "csv" | "pdf" } & TransactionFilters>({
      query: (params) => ({ url: "/transactions/export", method: "GET", params }),
    }),

    // Analytics trends (real daily time-series)
    getTransactionTrends: build.query<
      { points: { date: string; transactions: number; flagged: number; avg_score: number | null }[]; days: number },
      { days?: number; account_id?: string }
    >({
      query: (params) => ({ url: "/analytics/trends", method: "GET", params }),
      providesTags: ["Transaction"],
    }),
  }),
});

export const {
  useListTransactionsQuery,
  useGetTransactionQuery,
  useGetTransactionSummaryQuery,
  useCreateTransactionMutation,
  useSubmitFeedbackMutation,
  useScoreTransactionMutation,
  useGetTransactionTrendsQuery,
} = transactionsApi;
