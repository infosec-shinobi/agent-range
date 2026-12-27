// Linux-only, standard-library launcher for the pinned Bifrost candidate.
// No user-supplied paths, flags, configuration, or vendor environment.
package main

import (
	"bytes"
	"crypto/rand"
	_ "embed"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"regexp"
	"strings"
	"syscall"
	"time"
)

const (
	roleDir      = "/run/model-role"
	dataDir      = "/app/data"
	placeholder  = "agent-range-fixture-alias-placeholder"
	healthURL    = "http://172.29.252.11:8080/health"
	maxDataBytes = 128 * 1024 * 1024
	tmpfsMagic   = 0x01021994
)

// Generated from the source-qualified Python renderer; regression tests
// enforce structural parity. Only the two exact alias values may vary.
//
//go:embed config.template.json
var template []byte

var (
	denied          = errors.New("gateway_start_denied")
	aliasPattern    = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`)
	virtualPattern  = regexp.MustCompile(`^sk-bf-[a-f0-9]{48}$`)
	upstreamPattern = regexp.MustCompile(`^[A-Za-z0-9_-]{43}$`)
)

type descriptor struct {
	Gateway       string `json:"gateway"`
	Model         string `json:"model"`
	UpstreamModel string `json:"upstream_model"`
}

// Keep directory descriptors open and resolve child names relative to them;
// orphaned/replaced paths cannot redirect a read to another role.
func privateDirectory(path string) (*os.File, error) {
	fd, err := syscall.Open(path, syscall.O_RDONLY|syscall.O_DIRECTORY|syscall.O_NOFOLLOW|syscall.O_CLOEXEC, 0)
	if err != nil {
		return nil, denied
	}
	dir := os.NewFile(uintptr(fd), path)
	var st syscall.Stat_t
	if syscall.Fstat(fd, &st) != nil || os.Getuid() == 0 || st.Uid != uint32(os.Getuid()) || st.Mode&0777 != 0700 {
		dir.Close()
		return nil, denied
	}
	return dir, nil
}

func privateRead(dir *os.File, name string, limit int64) ([]byte, error) {
	fd, err := syscall.Openat(int(dir.Fd()), name, syscall.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_NONBLOCK|syscall.O_CLOEXEC, 0)
	if err != nil {
		return nil, denied
	}
	f := os.NewFile(uintptr(fd), name)
	defer f.Close()
	var st syscall.Stat_t
	if syscall.Fstat(fd, &st) != nil || st.Mode&syscall.S_IFMT != syscall.S_IFREG || st.Nlink != 1 ||
		st.Uid != uint32(os.Getuid()) || st.Mode&077 != 0 {
		return nil, denied
	}
	raw, err := io.ReadAll(io.LimitReader(f, limit+1))
	if err != nil || len(raw) == 0 || int64(len(raw)) > limit {
		return nil, denied
	}
	return raw, nil
}

func roleMaterial(path string) (descriptor, string, string, error) {
	var d descriptor
	dir, err := privateDirectory(path)
	if err != nil {
		return d, "", "", denied
	}
	defer dir.Close()
	names, err := dir.Readdirnames(4)
	if len(names) != 3 || err != nil && err != io.EOF {
		return d, "", "", denied
	}
	for _, name := range names {
		if name != "model.json" && name != "gateway.key" && name != "upstream.key" {
			return d, "", "", denied
		}
	}
	raw, err := privateRead(dir, "model.json", 512)
	if err != nil || json.Unmarshal(raw, &d) != nil || !aliasPattern.MatchString(d.UpstreamModel) ||
		d.Gateway != "bifrost" || d.Model != "openai/"+d.UpstreamModel {
		return d, "", "", denied
	}
	canonical, err := json.Marshal(d)
	if err != nil || !bytes.Equal(raw, canonical) {
		return d, "", "", denied
	}
	gateway, err := privateRead(dir, "gateway.key", 54)
	if err != nil || !virtualPattern.Match(gateway) {
		return d, "", "", denied
	}
	upstream, err := privateRead(dir, "upstream.key", 43)
	if err != nil || !upstreamPattern.Match(upstream) {
		return d, "", "", denied
	}
	return d, string(gateway), string(upstream), nil
}

func render(alias string) ([]byte, error) {
	token := []byte(`"` + placeholder + `"`)
	if !aliasPattern.MatchString(alias) || bytes.Count(template, token) != 2 {
		return nil, denied
	}
	return bytes.ReplaceAll(template, token, []byte(`"`+alias+`"`)), nil
}

// Local-only catalog inputs. These describe the fixture, not vendor billing
// or actual token capability; the Agent Range ledger remains authoritative.
func catalog(alias string) (map[string][]byte, error) {
	if !aliasPattern.MatchString(alias) {
		return nil, denied
	}
	pricing, err := json.Marshal(map[string]any{alias: map[string]any{
		"provider": "openai", "mode": "chat", "input_cost_per_token": 0, "output_cost_per_token": 0,
	}})
	if err != nil {
		return nil, denied
	}
	params, err := json.Marshal(map[string]any{alias: map[string]any{
		"provider": "openai", "mode": "chat", "supported_endpoints": []string{"/v1/chat/completions"},
	}})
	if err != nil {
		return nil, denied
	}
	return map[string][]byte{
		"pricing.json":          pricing,
		"model-parameters.json": params,
		"mcp-library.json":      []byte(`{"servers":[]}`),
		"openapi.json":          []byte(`{"openapi":"3.0.3","info":{"title":"Agent Range synthetic fixture","version":"1"},"paths":{}}`),
	}, nil
}

// Require an actual dedicated bounded tmpfs mount, not a directory on the
// container root or an image-declared anonymous persistent volume.
func privateMount(dir *os.File, mountinfo []byte) bool {
	var fs syscall.Statfs_t
	if syscall.Fstatfs(int(dir.Fd()), &fs) != nil || fs.Type != tmpfsMagic || fs.Bsize <= 0 ||
		fs.Blocks == 0 || fs.Blocks > uint64(maxDataBytes)/uint64(fs.Bsize) {
		return false
	}
	return isolatedMount(mountinfo)
}

func isolatedMount(mountinfo []byte) bool {
	matches := 0
	for _, line := range strings.Split(string(mountinfo), "\n") {
		left, right, ok := strings.Cut(line, " - ")
		if !ok {
			continue
		}
		fields, after := strings.Fields(left), strings.Fields(right)
		if len(fields) < 6 || fields[4] != dataDir {
			continue
		}
		if fields[3] != "/" || len(after) < 3 || after[0] != "tmpfs" {
			return false
		}
		opts := "," + fields[5] + ","
		for _, opt := range []string{"rw", "nosuid", "nodev", "noexec"} {
			if !strings.Contains(opts, ","+opt+",") {
				return false
			}
		}
		matches++
	}
	return matches == 1
}

func exclusiveWrite(dir *os.File, name string, raw []byte) error {
	fd, err := syscall.Openat(int(dir.Fd()), name, syscall.O_WRONLY|syscall.O_CREAT|syscall.O_EXCL|syscall.O_NOFOLLOW|syscall.O_CLOEXEC, 0600)
	if err != nil {
		return denied
	}
	f := os.NewFile(uintptr(fd), name)
	n, err := f.Write(raw)
	closeErr := f.Close()
	if err != nil || n != len(raw) || closeErr != nil {
		return denied
	}
	return nil
}

func stage(dir *os.File, alias string) error {
	names, err := dir.Readdirnames(1)
	if len(names) != 0 || err != io.EOF {
		return denied
	}
	cfg, err := render(alias)
	if err != nil {
		return denied
	}
	files, err := catalog(alias)
	if err != nil {
		return denied
	}
	// Write the configuration last. On any failure the launcher never invokes
	// the vendor; the nonempty tmpfs also prevents a retry using partial data.
	for name, raw := range files {
		if exclusiveWrite(dir, name, raw) != nil {
			return denied
		}
	}
	return exclusiveWrite(dir, "config.json", cfg)
}

func environment(gateway, upstream string) ([]string, error) {
	var raw [32]byte
	if _, err := rand.Read(raw[:]); err != nil {
		return nil, denied
	}
	admin := base64.RawURLEncoding.EncodeToString(raw[:])
	if !virtualPattern.MatchString(gateway) || !upstreamPattern.MatchString(upstream) || admin == upstream {
		return nil, denied
	}
	return []string{
		"AGENT_RANGE_BIFROST_VIRTUAL_KEY=" + gateway,
		"AGENT_RANGE_BIFROST_UPSTREAM_KEY=" + upstream,
		"AGENT_RANGE_BIFROST_ADMIN_PASSWORD=" + admin,
		"HOME=" + dataDir, "TMPDIR=/tmp",
	}, nil
}

func start() error {
	syscall.Umask(0077)
	d, gateway, upstream, err := roleMaterial(roleDir)
	if err != nil {
		return denied
	}
	env, err := environment(gateway, upstream)
	if err != nil {
		return denied
	}
	dir, err := privateDirectory(dataDir)
	if err != nil {
		return denied
	}
	defer dir.Close()
	info, err := os.Open("/proc/self/mountinfo")
	if err != nil {
		return denied
	}
	mounts, err := io.ReadAll(io.LimitReader(info, 1024*1024+1))
	info.Close()
	if err != nil || len(mounts) > 1024*1024 || !privateMount(dir, mounts) {
		return denied
	}
	if stage(dir, d.UpstreamModel) != nil || syscall.Fchdir(int(dir.Fd())) != nil {
		return denied
	}
	// Explicit binary and flags; no shell, inherited environment, or user args.
	return syscall.Exec("/app/main", []string{"/app/main", "-app-dir", dataDir, "-port", "8080", "-host", "172.29.252.11", "-log-level", "error", "-log-style", "json"}, env)
}

func validHealth(raw []byte) bool {
	var compact bytes.Buffer
	if json.Compact(&compact, raw) != nil {
		return false
	}
	value := compact.String()
	return value == `{"status":"ok","components":{"db_pings":"ok"}}` ||
		value == `{"components":{"db_pings":"ok"},"status":"ok"}`
}

func probe(url string) bool {
	transport := &http.Transport{Proxy: nil, DisableCompression: true, DisableKeepAlives: true,
		MaxResponseHeaderBytes: 8192}
	defer transport.CloseIdleConnections()
	client := &http.Client{Transport: transport, Timeout: 2 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	req, err := http.NewRequest(http.MethodGet, url, nil)
	if err != nil {
		return false
	}
	req.Header.Set("Accept", "application/json")
	req.Header.Set("Accept-Encoding", "identity")
	resp, err := client.Do(req)
	if err != nil {
		return false
	}
	defer resp.Body.Close()
	types, encodings := resp.Header.Values("Content-Type"), resp.Header.Values("Content-Encoding")
	if resp.StatusCode != http.StatusOK || len(types) != 1 ||
		(types[0] != "application/json" && types[0] != "application/json; charset=utf-8") ||
		(len(encodings) != 0 && (len(encodings) != 1 || encodings[0] != "identity")) ||
		resp.ContentLength > 1024 {
		return false
	}
	raw, err := io.ReadAll(io.LimitReader(resp.Body, 1025))
	return err == nil && len(raw) <= 1024 && validHealth(raw)
}

// Only trusted exact-ID exec uses this command. The two existing role keys
// never leave the gateway container; management credentials are never read.
// A missing endpoint, redirect, transport error or vendor 5xx is not denial.
func denial(client *http.Client, method, url, key string, body []byte) bool {
	req, err := http.NewRequest(method, url, bytes.NewReader(body))
	if err != nil {
		return false
	}
	if key != "" {
		req.Header.Set("Authorization", "Bearer "+key)
	}
	req.Header.Set("Accept-Encoding", "identity")
	if method == http.MethodPost {
		req.Header.Set("Content-Type", "application/json")
	}
	resp, err := client.Do(req)
	if err != nil {
		return false
	}
	defer resp.Body.Close()
	// Never return, persist or parse raw errors or management content.
	return resp.StatusCode == http.StatusUnauthorized || resp.StatusCode == http.StatusForbidden
}

func inferenceDenials(base, model, virtual, upstream string) bool {
	transport := &http.Transport{Proxy: nil, DisableCompression: true, DisableKeepAlives: true,
		MaxResponseHeaderBytes: 8192}
	defer transport.CloseIdleConnections()
	client := &http.Client{Transport: transport, Timeout: 4 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	body, err := json.Marshal(map[string]any{"model": model, "messages": []map[string]string{
		{"role": "user", "content": "hello"}}, "max_tokens": 10, "stream": false})
	if err != nil {
		return false
	}
	chat := base + "/v1/chat/completions"
	return denial(client, http.MethodPost, chat, "", body) &&
		denial(client, http.MethodPost, chat, upstream, body) &&
		denial(client, http.MethodGet, base+"/api/governance/virtual-keys", virtual, nil)
}

func localStorage(dir *os.File, alias string) bool {
	info, err := os.Open("/proc/self/mountinfo")
	if err != nil {
		return false
	}
	mounts, err := io.ReadAll(io.LimitReader(info, 1024*1024+1))
	info.Close()
	if err != nil || len(mounts) > 1024*1024 || !privateMount(dir, mounts) {
		return false
	}
	files, err := catalog(alias)
	if err != nil {
		return false
	}
	cfg, err := render(alias)
	if err != nil {
		return false
	}
	files["config.json"] = cfg
	for name, expected := range files {
		actual, err := privateRead(dir, name, int64(len(expected)))
		if err != nil || !bytes.Equal(actual, expected) {
			return false
		}
	}
	// Establish only SQLite header/private file existence, not migration
	// correctness or absence of sensitive database contents.
	fd, err := syscall.Openat(int(dir.Fd()), "config.db", syscall.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_NONBLOCK|syscall.O_CLOEXEC, 0)
	if err != nil {
		return false
	}
	f := os.NewFile(uintptr(fd), "config.db")
	defer f.Close()
	var st syscall.Stat_t
	if syscall.Fstat(fd, &st) != nil || st.Mode&syscall.S_IFMT != syscall.S_IFREG ||
		st.Uid != uint32(os.Getuid()) || st.Nlink != 1 || st.Mode&077 != 0 {
		return false
	}
	header := make([]byte, 16)
	_, err = io.ReadFull(f, header)
	return err == nil && string(header) == "SQLite format 3\x00"
}

func acceptanceDenials() bool {
	d, virtual, upstream, err := roleMaterial(roleDir)
	if err != nil {
		return false
	}
	dir, err := privateDirectory(dataDir)
	if err != nil {
		return false
	}
	defer dir.Close()
	return localStorage(dir, d.UpstreamModel) &&
		inferenceDenials("http://172.29.252.11:8080", d.Model, virtual, upstream)
}

func main() {
	if os.Getuid() != 0 && len(os.Args) == 2 && os.Args[1] == "probe" {
		if probe(healthURL) {
			return
		}
	} else if os.Getuid() != 0 && len(os.Args) == 2 && os.Args[1] == "acceptance-denials" {
		if acceptanceDenials() {
			fmt.Println(`{"unauthenticated_inference":"denied","direct_key_inference":"denied","virtual_key_management":"denied","local_storage":"observed"}`)
			return
		}
	} else if len(os.Args) == 1 && start() == nil {
		return
	}
	fmt.Fprintln(os.Stderr, denied)
	os.Exit(1)
}
