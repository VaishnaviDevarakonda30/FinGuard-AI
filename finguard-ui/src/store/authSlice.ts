import { createAsyncThunk, createSlice, type PayloadAction } from "@reduxjs/toolkit";
import apiClient from "@/lib/axios";
import type {
  LoginRequest,
  LoginResponse,
  MFASetupResponse,
  RegisterRequest,
  TokenResponse,
  User,
} from "@/types";

interface AuthState {
  user: User | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  loading: boolean;
  error: string | null;
  mfaPending: boolean;
  mfaToken: string | null;
}

function loadTokens() {
  return {
    accessToken: localStorage.getItem("access_token"),
  };
}

const initial = loadTokens();

const initialState: AuthState = {
  user: null,
  accessToken: initial.accessToken,
  isAuthenticated: !!initial.accessToken,
  loading: false,
  error: null,
  mfaPending: false,
  mfaToken: null,
};

// ── Thunks ────────────────────────────────────────────────────────────────────

export const loginThunk = createAsyncThunk(
  "auth/login",
  async (creds: LoginRequest, { rejectWithValue }) => {
    try {
      const { data } = await apiClient.post<LoginResponse>("/auth/login", creds);
      return data;
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { error?: { message?: string } } } })
          ?.response?.data?.error?.message ?? "Login failed";
      return rejectWithValue(msg);
    }
  }
);

export const registerThunk = createAsyncThunk(
  "auth/register",
  async (payload: RegisterRequest, { rejectWithValue }) => {
    try {
      const { data } = await apiClient.post("/auth/register", payload);
      return data;
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { error?: { message?: string } } } })
          ?.response?.data?.error?.message ?? "Registration failed";
      return rejectWithValue(msg);
    }
  }
);

export const fetchMeThunk = createAsyncThunk(
  "auth/fetchMe",
  async (_, { rejectWithValue }) => {
    try {
      const { data } = await apiClient.get<User>("/auth/me");
      return data;
    } catch {
      return rejectWithValue("Session expired");
    }
  }
);

export const logoutThunk = createAsyncThunk("auth/logout", async () => {
  try {
    await apiClient.post("/auth/logout");
  } finally {
    localStorage.clear();
  }
});

export const verifyMfaThunk = createAsyncThunk(
  "auth/verifyMfa",
  async ({ mfaToken, code }: { mfaToken: string; code: string }, { rejectWithValue }) => {
    try {
      const { data } = await apiClient.post<TokenResponse>(
        `/auth/mfa/verify?mfa_token=${mfaToken}`,
        { code }
      );
      return data;
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { error?: { message?: string } } } })
          ?.response?.data?.error?.message ?? "MFA verification failed";
      return rejectWithValue(msg);
    }
  }
);

export const setupMfaThunk = createAsyncThunk("auth/setupMfa", async () => {
  const { data } = await apiClient.post<MFASetupResponse>("/auth/mfa/setup");
  return data;
});

// ── Slice ─────────────────────────────────────────────────────────────────────

const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    clearError(state) {
      state.error = null;
    },
    setUser(state, action: PayloadAction<User>) {
      state.user = action.payload;
    },
    forceLogout(state) {
      state.user = null;
      state.accessToken = null;
      state.isAuthenticated = false;
      state.mfaPending = false;
      state.mfaToken = null;
      localStorage.clear();
    },
  },
  extraReducers: (builder) => {
    // Login
    builder
      .addCase(loginThunk.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(loginThunk.fulfilled, (state, { payload }) => {
        state.loading = false;
        if (payload.mfa_required) {
          state.mfaPending = true;
          state.mfaToken = payload.mfa_token;
        } else {
          state.accessToken = payload.access_token;
          state.isAuthenticated = true;
          localStorage.setItem("access_token", payload.access_token);
          // Store compound refresh token parts
          const parts = payload.refresh_token.split(".");
          // Hint is the first JWT (3 dot-segments), opaque is the last segment
          // We store the full string and hint separately for the refresh call
          localStorage.setItem("refresh_token", payload.refresh_token);
          localStorage.setItem("refresh_hint", parts.slice(0, 3).join("."));
        }
      })
      .addCase(loginThunk.rejected, (state, { payload }) => {
        state.loading = false;
        state.error = payload as string;
      });

    // MFA verify
    builder
      .addCase(verifyMfaThunk.pending, (state) => { state.loading = true; })
      .addCase(verifyMfaThunk.fulfilled, (state, { payload }) => {
        state.loading = false;
        state.mfaPending = false;
        state.mfaToken = null;
        state.accessToken = payload.access_token;
        state.isAuthenticated = true;
        localStorage.setItem("access_token", payload.access_token);
        localStorage.setItem("refresh_token", payload.refresh_token);
        // Extract and store the hint JWT (first 3 dot-segments of the compound token)
        const parts = payload.refresh_token.split(".");
        localStorage.setItem("refresh_hint", parts.slice(0, 3).join("."));
      })
      .addCase(verifyMfaThunk.rejected, (state, { payload }) => {
        state.loading = false;
        state.error = payload as string;
      });

    // Register
    builder
      .addCase(registerThunk.pending, (state) => { state.loading = true; state.error = null; })
      .addCase(registerThunk.fulfilled, (state) => { state.loading = false; })
      .addCase(registerThunk.rejected, (state, { payload }) => {
        state.loading = false;
        state.error = payload as string;
      });

    // Fetch me
    builder
      .addCase(fetchMeThunk.fulfilled, (state, { payload }) => {
        state.user = payload;
        state.isAuthenticated = true;
      })
      .addCase(fetchMeThunk.rejected, (state) => {
        state.user = null;
        state.accessToken = null;
        state.isAuthenticated = false;
        localStorage.clear();
      });

    // Logout
    builder.addCase(logoutThunk.fulfilled, (state) => {
      state.user = null;
      state.accessToken = null;
      state.isAuthenticated = false;
    });
  },
});

export const { clearError, setUser, forceLogout } = authSlice.actions;
export default authSlice.reducer;
