package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestWalkUpProjectRoot(t *testing.T) {
	root := t.TempDir()
	cliPath := filepath.Join(root, "smart_calendar", "cli.py")
	if err := os.MkdirAll(filepath.Dir(cliPath), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(cliPath, []byte("print('ok')\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	start := filepath.Join(root, "cmd", "mycalender")
	if err := os.MkdirAll(start, 0o755); err != nil {
		t.Fatal(err)
	}

	got, ok := walkUpProjectRoot(start)
	if !ok {
		t.Fatal("expected to find project root")
	}
	if got != root {
		t.Fatalf("expected %s, got %s", root, got)
	}
}

func TestWithPythonPathPrependsRoot(t *testing.T) {
	root := "/tmp/mycalender"
	env := []string{"HOME=/tmp/test", "PYTHONPATH=/tmp/old"}

	result := withPythonPath(env, root)
	var pythonPath string
	for _, item := range result {
		if strings.HasPrefix(item, "PYTHONPATH=") {
			pythonPath = strings.TrimPrefix(item, "PYTHONPATH=")
		}
	}

	if pythonPath == "" {
		t.Fatal("expected PYTHONPATH to be set")
	}
	expectedPrefix := root + string(os.PathListSeparator)
	if !strings.HasPrefix(pythonPath, expectedPrefix) {
		t.Fatalf("expected PYTHONPATH to start with %s, got %s", expectedPrefix, pythonPath)
	}
}
