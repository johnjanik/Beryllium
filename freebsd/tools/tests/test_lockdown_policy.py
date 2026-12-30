# SPDX-License-Identifier: GPL-3.0-only
"""Run the applied FreeBSD lockdown control flow with synthetic outcomes.

No syscalls from the policy reach the host. This checks the decision to
return failure to PCHECK, not Chromium termination or the FreeBSD ABI.
"""

import unittest

from policy_fixture import applied, exercise, function


class LockdownPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, = applied("sandbox/policy/freebsd/sandbox_freebsd.cc")
        cls.code = (FIXTURE + function(cls.source, "struct Confinement {") + ";\n"
                    + function(cls.source, "bool HardenRenderer(")
                    + function(cls.source, "Confinement ConfineDescriptors(")
                    + function(cls.source, "bool LockDownRenderer(") + CASES)

    def test_shared_entry_point(self):
        self.assertIn("PCHECK(LockDownRenderer(requested, &confinement))", self.source)
        self.assertIn("kRenderer || confined_utility", self.source)
        self.assertIn("kBerylliumRendererHardening, base::FEATURE_ENABLED_BY_DEFAULT",
                      self.source)
        self.assertIn("kBerylliumRendererTraceable, base::FEATURE_DISABLED_BY_DEFAULT",
                      self.source)

    def test_setup_and_failure_paths(self):
        exercise(self.code, "-DPROC_NO_NEW_PRIVS_CTL=1")

    def test_headers_without_no_new_privileges(self):
        exercise(self.code)


FIXTURE = r"""
#include <cassert>
#include <cerrno>
#include <cstddef>
#include <cstring>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

namespace fixture {
using u_int = unsigned;
enum Step { ok, snapshot, directory, rights, streams, privileges, core, fork_limit,
            trace, enter, readback, no_mode };
Step failure;
int threads;
std::string calls;
// Trace order: warm up, count, expect confinement, snapshot, close directory,
// limit rights, stdio, privileges, core, fork, trace, marker, enter, get mode.
struct kinfo_file {
  int kf_structsize, kf_fd;
  char kf_path[32];
};
constexpr int CTL_KERN = 1, KERN_PROC = 2, KERN_PROC_FILEDESC = 3;
int sysctl(int*, int, void* out, size_t* size, void*, int) {
  if (failure == snapshot) return -1;
  kinfo_file files[] = {{sizeof(kinfo_file), 3, "/"},
                        {sizeof(kinfo_file), 4, "/assets/en.pak"}};
  if (out) {
    assert(*size >= sizeof(files));
    std::memcpy(out, files, sizeof(files));
    calls += 's';
  }
  *size = sizeof(files);
  return 0;
}
int close(int fd) { assert(fd == 3); calls += 'd'; return failure == directory; }
namespace base {
struct FilePath {
  bool empty() const { return false; }
  FilePath AsEndingWithSeparator() const { return {}; }
  std::string value() const { return "/assets/"; }
};
constexpr int DIR_ASSETS = 1;
struct PathService { static bool Get(int, FilePath*) { return true; } };
struct FeatureList { static bool IsEnabled(bool flag) { return flag; } };
std::string NumberToString(int n) { return std::to_string(n); }
namespace freebsd {
enum class DescriptorKind { kReadOnlyFile, kDirectory };
DescriptorKind DescriptorKindFromKinfo(const kinfo_file& kf, std::string*) {
  return kf.kf_fd == 3 ? DescriptorKind::kDirectory : DescriptorKind::kReadOnlyFile;
}
bool LimitDescriptorRights(int fd, DescriptorKind) {
  assert(fd == 4);
  calls += 'r';
  if (failure == rights) { errno = EBADF; return false; }
  return true;
}
void ExpectConfinement() { calls += 'x'; }
}
}
constexpr bool kBerylliumRendererHardening = true, kBerylliumRendererTraceable = false;
constexpr bool kBerylliumCapsicumTrap = false;
constexpr int PROC_NO_NEW_PRIVS_ENABLE = 1, PROC_TRACE_CTL = 2, PROC_TRACE_CTL_DISABLE = 3;
constexpr int PROC_TRAPCAP_CTL_ENABLE = 4, PROC_TRAPCAP_CTL = 5, P_PID = 6;
constexpr int RLIMIT_CORE = 1, RLIMIT_NPROC = 2;
struct rlimit { int soft, hard; };
int getpid() { return 100; }
int procctl(int, int, int op, int* val) {
  if (op == PROC_TRACE_CTL) {
    assert(*val == PROC_TRACE_CTL_DISABLE);
    calls += 't';
    return failure == trace;
  }
  assert(op == 1 && *val == PROC_NO_NEW_PRIVS_ENABLE);
  calls += 'p';
  return failure == privileges;
}
int setrlimit(int resource, const rlimit* value) {
  assert(value->soft == value->hard);
  assert(value->hard == (resource == RLIMIT_CORE ? 0 : 1));
  calls += resource == RLIMIT_CORE ? 'c' : 'f';
  return failure == (resource == RLIMIT_CORE ? core : fork_limit);
}
#define LOG(level) std::ostringstream()
#define PLOG(level) LOG(level)
const char* g_lockdown_label = "renderer";
int g_trap_module_count = 0;
bool ReportRefusedCalls() { return true; }
void WarmUpForCapabilityMode() { calls += 'w'; }
void WriteLockdownMarker() { calls += 'm'; }
int ThreadCount(std::string*) { calls += 'n'; return threads; }
int caph_limit_stdio() { calls += 'i'; return failure == streams; }
int cap_enter() { calls += 'e'; return failure == enter; }
int cap_getmode(u_int* mode) {
  calls += 'g';
  *mode = failure != no_mode;
  return failure == readback;
}
"""

CASES = r"""
void run() {
  Confinement c;
  assert(LockDownRenderer(false, &c) && calls == "wm");
  for (threads = -1; threads <= 2; ++threads) {
    if (threads == 1) continue;
    calls.clear();
    assert(!LockDownRenderer(true, &c) && calls == "wn");
    assert(!c.violation.empty());
  }
  threads = 1;
  calls.clear();
#ifdef PROC_NO_NEW_PRIVS_CTL
  assert(LockDownRenderer(true, &c) && calls == "wnxsdripcftmeg");
  assert(c.limited == 1 && c.closed_directories == 1 && c.threads == 1);
  for (Step step : {snapshot, directory, rights, streams, privileges, core,
                    fork_limit, trace, enter, readback, no_mode}) {
    calls.clear();
    failure = step;
    assert(!LockDownRenderer(true, &c));
    if (step < enter) assert(calls.find('e') == std::string::npos);
    if (step == enter) assert(calls.back() == 'e');
  }
#else
  assert(!LockDownRenderer(true, &c) && errno == ENOSYS);
  assert(calls == "wnxsdri");
#endif
}
}
int main() { fixture::run(); }
"""
