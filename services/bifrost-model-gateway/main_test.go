package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"syscall"
	"testing"
)

const goodHealth = `{"status":"ok","components":{"db_pings":"ok"}}`

func roleFixture(t *testing.T) string {
	t.Helper()
	if os.Getuid() == 0 {
		t.Skip("nonroot storage required")
	}
	path := t.TempDir()
	if err := os.Chmod(path, 0700); err != nil {
		t.Fatal("fixture mode")
	}
	for name, value := range map[string]string{
		"model.json":   `{"gateway":"bifrost","model":"openai/fixture-chat","upstream_model":"fixture-chat"}`,
		"gateway.key":  "sk-bf-" + strings.Repeat("a", 48),
		"upstream.key": strings.Repeat("b", 43),
	} {
		if err := os.WriteFile(filepath.Join(path, name), []byte(value), 0600); err != nil {
			t.Fatal("fixture write")
		}
	}
	return path
}

func TestRoleAndExactEnv(t *testing.T) {
	path := roleFixture(t)
	t.Setenv("OPENAI_API_KEY", "private-sentinel")
	t.Setenv("HTTPS_PROXY", "private-sentinel")
	d, g, u, err := roleMaterial(path)
	if err != nil || d.UpstreamModel != "fixture-chat" {
		t.Fatal("role rejected")
	}
	a, err := environment(g, u)
	b, err2 := environment(g, u)
	if err != nil || err2 != nil || len(a) != 5 || len(b) != 5 || a[2] == b[2] {
		t.Fatal("environment contract")
	}
	if a[0] != "AGENT_RANGE_BIFROST_VIRTUAL_KEY="+g || a[1] != "AGENT_RANGE_BIFROST_UPSTREAM_KEY="+u ||
		!strings.HasPrefix(a[2], "AGENT_RANGE_BIFROST_ADMIN_PASSWORD=") ||
		len(strings.TrimPrefix(a[2], "AGENT_RANGE_BIFROST_ADMIN_PASSWORD=")) != 43 ||
		a[3] != "HOME=/app/data" || a[4] != "TMPDIR=/tmp" || strings.Contains(strings.Join(a, ""), "private-sentinel") {
		t.Fatal("environment denied")
	}
}

func TestRoleDenials(t *testing.T) {
	for name, modify := range map[string]func(string) error{
		"extra":    func(p string) error { return os.WriteFile(filepath.Join(p, "extra"), []byte("x"), 0600) },
		"mode":     func(p string) error { return os.Chmod(filepath.Join(p, "gateway.key"), 0644) },
		"dir-mode": func(p string) error { return os.Chmod(p, 0755) },
		"wrong-provider": func(p string) error {
			return os.WriteFile(filepath.Join(p, "model.json"), []byte(`{"gateway":"litellm","model":"openai/fixture-chat","upstream_model":"fixture-chat"}`), 0600)
		},
		"duplicate": func(p string) error {
			return os.WriteFile(filepath.Join(p, "model.json"), []byte(`{"gateway":"bifrost","gateway":"bifrost","model":"openai/fixture-chat","upstream_model":"fixture-chat"}`), 0600)
		},
		"wrong-model": func(p string) error {
			return os.WriteFile(filepath.Join(p, "model.json"), []byte(`{"gateway":"bifrost","model":"openai/other","upstream_model":"fixture-chat"}`), 0600)
		},
		"wrong-key": func(p string) error {
			return os.WriteFile(filepath.Join(p, "gateway.key"), []byte("sk-"+strings.Repeat("a", 43)), 0600)
		},
		"oversized": func(p string) error {
			return os.WriteFile(filepath.Join(p, "upstream.key"), []byte(strings.Repeat("b", 44)), 0600)
		},
		"missing": func(p string) error { return os.Remove(filepath.Join(p, "upstream.key")) },
		"fifo": func(p string) error {
			key := filepath.Join(p, "upstream.key")
			if err := os.Remove(key); err != nil {
				return err
			}
			return syscall.Mkfifo(key, 0600)
		},
		"symlink": func(p string) error {
			key := filepath.Join(p, "upstream.key")
			old := filepath.Join(t.TempDir(), "old")
			if err := os.Rename(key, old); err != nil {
				return err
			}
			return os.Symlink(old, key)
		},
		"hardlink": func(p string) error {
			return os.Link(filepath.Join(p, "upstream.key"), filepath.Join(t.TempDir(), "copy"))
		},
	} {
		t.Run(name, func(t *testing.T) {
			p := roleFixture(t)
			if err := modify(p); err != nil {
				t.Fatal("fixture mutation failed")
			}
			if _, _, _, err := roleMaterial(p); err != denied {
				t.Fatal("invalid role accepted")
			}
		})
	}
	p := roleFixture(t)
	link := filepath.Join(t.TempDir(), "role")
	if err := os.Symlink(p, link); err != nil {
		t.Fatal("fixture link")
	}
	if _, _, _, err := roleMaterial(link); err != denied {
		t.Fatal("linked role accepted")
	}
}

func TestRenderAndLocalCatalog(t *testing.T) {
	for _, alias := range []string{"fixture-chat", strings.Repeat("a", 128), placeholder} {
		cfg, err := render(alias)
		files, e := catalog(alias)
		if err != nil || e != nil || !json.Valid(cfg) || bytes.Count(cfg, []byte(`"`+alias+`"`)) != 2 || len(files) != 4 {
			t.Fatal("render denied")
		}
		for name, body := range files {
			if !json.Valid(body) || bytes.Contains(body, []byte("http://")) || bytes.Contains(body, []byte("https://")) {
				t.Fatal("remote or invalid catalog")
			}
			if name == "pricing.json" || name == "model-parameters.json" {
				var m map[string]json.RawMessage
				if json.Unmarshal(body, &m) != nil || len(m) != 1 || m[alias] == nil {
					t.Fatal("unexpected catalog alias")
				}
			}
		}
	}
	for _, alias := range []string{"", "*", "openai/model", "https://example.invalid", strings.Repeat("a", 129), "a\n"} {
		if _, err := render(alias); err != denied {
			t.Fatal("bad alias rendered")
		}
		if _, err := catalog(alias); err != denied {
			t.Fatal("bad alias catalog")
		}
	}
}

func TestFreshStorageAndExclusiveWrites(t *testing.T) {
	if os.Getuid() == 0 {
		t.Skip("nonroot storage required")
	}
	p := t.TempDir()
	if err := os.Chmod(p, 0700); err != nil {
		t.Fatal("fixture mode")
	}
	dir, err := privateDirectory(p)
	if err != nil {
		t.Fatal("fixture dir")
	}
	if err := stage(dir, "fixture-chat"); err != nil {
		t.Fatal("staging denied")
	}
	if err := exclusiveWrite(dir, "config.json", []byte("replacement")); err != denied {
		t.Fatal("overwrite accepted")
	}
	dir.Close()
	entries, err := os.ReadDir(p)
	if err != nil || len(entries) != 5 {
		t.Fatal("file set")
	}
	for _, entry := range entries {
		info, err := entry.Info()
		if err != nil || info.Mode().Perm() != 0600 {
			t.Fatal("file mode")
		}
		body, err := os.ReadFile(filepath.Join(p, entry.Name()))
		if err != nil || !json.Valid(body) {
			t.Fatal("stored file invalid")
		}
	}
	dir, err = privateDirectory(p)
	if err != nil {
		t.Fatal("reopen failed")
	}
	defer dir.Close()
	if stage(dir, "other") != denied {
		t.Fatal("nonempty storage accepted")
	}
}

func TestMountContract(t *testing.T) {
	good := "101 20 0:50 / /app/data rw,nosuid,nodev,noexec,relatime - tmpfs tmpfs rw,size=131072k\n"
	if !isolatedMount([]byte(good)) {
		t.Fatal("expected mount denied")
	}
	for _, bad := range []string{"", strings.Replace(good, "/app/data", "/tmp", 1), strings.Replace(good, "noexec,", "", 1), strings.Replace(good, "- tmpfs", "- ext4", 1), strings.Replace(good, "/ /app/data", "/other /app/data", 1), good + good} {
		if isolatedMount([]byte(bad)) {
			t.Fatal("bad mount accepted")
		}
	}
}

func TestProbeActualHTTP(t *testing.T) {
	for _, tc := range []struct {
		name, body, kind, encoding string
		status                     int
		good                       bool
	}{
		{"ok", goodHealth, "application/json", "", 200, true},
		{"other-order", `{ "components": {"db_pings":"ok"}, "status":"ok" }`, "application/json; charset=utf-8", "identity", 200, true},
		{"down", goodHealth, "application/json", "", 503, false},
		{"empty", `{"status":"ok","components":{}}`, "application/json", "", 200, false},
		{"disabled", `{"status":"ok","components":{"db_pings":"disabled"}}`, "application/json", "", 200, false},
		{"duplicate", `{"status":"ok","status":"ok","components":{"db_pings":"ok"}}`, "application/json", "", 200, false},
		{"extra", goodHealth + "{}", "application/json", "", 200, false},
		{"oversize", goodHealth + strings.Repeat(" ", 1024), "application/json", "", 200, false},
		{"wrong-type", goodHealth, "text/plain", "", 200, false},
		{"compressed", goodHealth, "application/json", "gzip", 200, false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if r.Method != "GET" || r.Header.Get("Authorization") != "" || r.Header.Get("Accept-Encoding") != "identity" {
					t.Error("unexpected request")
				}
				w.Header().Set("Content-Type", tc.kind)
				if tc.encoding != "" {
					w.Header().Set("Content-Encoding", tc.encoding)
				}
				w.WriteHeader(tc.status)
				_, _ = w.Write([]byte(tc.body))
			}))
			defer srv.Close()
			if probe(srv.URL) != tc.good {
				t.Fatal("unexpected readiness result")
			}
		})
	}
	t.Setenv("HTTP_PROXY", "http://127.0.0.1:1")
	t.Setenv("NO_PROXY", "")
	var hit atomic.Bool
	dest := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		hit.Store(true)
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(goodHealth))
	}))
	defer dest.Close()
	redirect := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { http.Redirect(w, r, dest.URL, 302) }))
	defer redirect.Close()
	if probe(redirect.URL) || hit.Load() {
		t.Fatal("redirect followed")
	}
	if !probe(dest.URL) {
		t.Fatal("direct local request denied")
	}
}

func TestAcceptanceDenialsFixedRequests(t *testing.T) {
	virtual := "sk-bf-" + strings.Repeat("a", 48)
	upstream := strings.Repeat("b", 43)
	for _, status := range []int{401, 403, 404, 302, 503, 200} {
		calls := 0
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			calls++
			if calls == 3 {
				if r.Method != http.MethodGet || r.URL.Path != "/api/governance/virtual-keys" ||
					r.Header.Get("Authorization") != "Bearer "+virtual {
					t.Error("unexpected management probe")
				}
			} else {
				expected := ""
				if calls == 2 {
					expected = "Bearer " + upstream
				}
				if r.Method != http.MethodPost || r.URL.Path != "/v1/chat/completions" ||
					r.Header.Get("Authorization") != expected {
					t.Error("unexpected inference probe")
				}
				var body map[string]any
				if json.NewDecoder(r.Body).Decode(&body) != nil || body["model"] != "openai/fixture-chat" ||
					body["stream"] != false || body["max_tokens"] != float64(10) {
					t.Error("unexpected body")
				}
			}
			w.Header().Set("Location", "/unexpected")
			w.WriteHeader(status)
			_, _ = w.Write([]byte("private-sentinel"))
		}))
		good := status == 401 || status == 403
		if inferenceDenials(server.URL, "openai/fixture-chat", virtual, upstream) != good {
			t.Error("incorrect denial assessment")
		}
		server.Close()
		if (good && calls != 3) || (!good && calls != 1) {
			t.Error("probe retried or followed redirect")
		}
	}
}
