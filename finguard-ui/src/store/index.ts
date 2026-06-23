import { configureStore } from "@reduxjs/toolkit";
import { useDispatch, useSelector, type TypedUseSelectorHook } from "react-redux";

import authReducer from "./authSlice";
import { transactionsApi } from "./api/transactionsApi";
import { alertsApi } from "./api/alertsApi";
import { accountsApi } from "./api/accountsApi";
import { fraudApi } from "./api/fraudApi";

export const store = configureStore({
  reducer: {
    auth: authReducer,
    [transactionsApi.reducerPath]: transactionsApi.reducer,
    [alertsApi.reducerPath]: alertsApi.reducer,
    [accountsApi.reducerPath]: accountsApi.reducer,
    [fraudApi.reducerPath]: fraudApi.reducer,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware().concat(
      transactionsApi.middleware,
      alertsApi.middleware,
      accountsApi.middleware,
      fraudApi.middleware,
    ),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;

export const useAppDispatch: () => AppDispatch = useDispatch;
export const useAppSelector: TypedUseSelectorHook<RootState> = useSelector;
