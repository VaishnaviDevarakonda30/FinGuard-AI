import { createApi } from "@reduxjs/toolkit/query/react";
import { axiosBaseQuery } from "./baseQuery";
import type { Account, AccountRiskProfile } from "@/types";

export const accountsApi = createApi({
  reducerPath: "accountsApi",
  baseQuery: axiosBaseQuery(),
  tagTypes: ["Account"],
  endpoints: (build) => ({
    listAccounts: build.query<Account[], void>({
      query: () => ({ url: "/accounts", method: "GET" }),
      providesTags: ["Account"],
    }),

    getAccount: build.query<Account, string>({
      query: (id) => ({ url: `/accounts/${id}`, method: "GET" }),
      providesTags: (_r, _e, id) => [{ type: "Account", id }],
    }),

    getAccountRiskProfile: build.query<AccountRiskProfile, string>({
      query: (id) => ({ url: `/accounts/${id}/risk-profile`, method: "GET" }),
      providesTags: (_r, _e, id) => [{ type: "Account", id }],
    }),

    createAccount: build.mutation<Account, { institution: string; account_number: string; account_type: string; currency: string }>({
      query: (body) => ({ url: "/accounts", method: "POST", data: body }),
      invalidatesTags: ["Account"],
    }),

    deleteAccount: build.mutation<void, string>({
      query: (id) => ({ url: `/accounts/${id}`, method: "DELETE" }),
      invalidatesTags: ["Account"],
    }),
  }),
});

export const {
  useListAccountsQuery,
  useGetAccountQuery,
  useGetAccountRiskProfileQuery,
  useCreateAccountMutation,
  useDeleteAccountMutation,
} = accountsApi;
