import { createApi } from "@reduxjs/toolkit/query/react";
import { axiosBaseQuery } from "./baseQuery";
import type { ModelInfo, PredictionRequest, PredictionResponse } from "@/types";

export const fraudApi = createApi({
  reducerPath: "fraudApi",
  baseQuery: axiosBaseQuery(),
  endpoints: (build) => ({
    scoreTransaction: build.mutation<PredictionResponse, PredictionRequest>({
      query: (body) => ({ url: "/fraud/score", method: "POST", data: body }),
    }),

    getModelInfo: build.query<ModelInfo, void>({
      query: () => ({ url: "/fraud/model/info", method: "GET" }),
    }),
  }),
});

export const { useScoreTransactionMutation, useGetModelInfoQuery } = fraudApi;
