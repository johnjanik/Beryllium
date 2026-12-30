# SPDX-License-Identifier: GPL-3.0-only
"""Capsicum policy decisions, with a separate native kernel check on FreeBSD."""

from pathlib import Path
import sys
import unittest

from policy_fixture import applied, exercise, function
from test_no_builtin_servers import hunks

PATCH = (Path(__file__).resolve().parents[3] / "patches/security"
         / "beryllium-checked-descriptor-limits.patch")


def last_hunk(file):
    """New side of a Chromium hunk. No Chromium checkout or fetch in CI."""
    _, lines = hunks(PATCH.read_text(encoding="utf-8"), "mojo/core/ipcz_driver/" + file)[-1]
    return "\n".join(line[1:] for line in lines if line.startswith((" ", "+")))


class DescriptorPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.header = applied("base/posix/capsicum_rights.cc",
                                         "base/posix/capsicum_rights.h")

    def test_transfer_and_local_fallbacks(self):
        # Use the actual batch guard from the transport patch. Simulate the
        # result of peer classification and count arrivals at the queue.
        batch = last_hunk("transport.cc")
        batch = batch[batch.index("  if (beryllium_to_confined_pid"):]
        self.assertIn("[[nodiscard]] BASE_EXPORT bool LimitSentDescriptor(", self.header)
        self.assertIn("if (!sent) {\n      return IPCZ_RESULT_FAILED_PRECONDITION;",
                      last_hunk("driver.cc"))
        exercise(FAKE + function(self.source, "bool LimitSentDescriptor(")
                 + function(self.source, "void LimitReceivedDescriptor(")
                 + function(self.source, "void LimitCreatedSocketPair(")
                 + TRANSPORT + batch + CASES)

    def test_rights_allowlists(self):
        policy = function(self.source, "bool PolicyFor(")
        cases = dict(part.split(":", 1) for part in policy.split("case DescriptorKind::")[1:])
        self.assertIn("return false", cases["kDirectory"])
        self.assertNotIn("CAP_WRITE", cases["kReadOnlyFile"])
        self.assertNotIn("CAP_PWRITE", cases["kReadOnlyFile"])
        self.assertNotIn("CAP_MMAP_RW", cases["kReadOnlyFile"])
        self.assertIn("CAP_PWRITE", cases["kWritableFile"])
        self.assertNotIn("CAP_FTRUNCATE", cases["kSharedMemory"])
        for right in ("CAP_CONNECT", "CAP_BIND", "CAP_ACCEPT", "CAP_LISTEN",
                      "CAP_LOOKUP", "CAP_FEXECVE", "CAP_MMAP_X", "CAP_MMAP_RWX"):
            self.assertNotIn(right, policy)
        self.assertEqual([k for k, body in cases.items() if "CAP_IOCTL" in body], ["kEvent"])
        self.assertIn("kEventIoctls[] = {FIONREAD}", self.source)

    @unittest.skipUnless(sys.platform.startswith("freebsd"), "requires the FreeBSD kernel")
    def test_native_read_only_and_empty_rights(self):
        # Only this subprocess enters capability mode. Use a temporary
        # regular file owned by this test and inspect the kernel's rights.
        constants = self.source[self.source.index("constexpr uint32_t kGetFl"):
                                self.source.index("// The policy, per kind")]
        exercise(NATIVE + function(self.header, "enum class DescriptorKind {") + ";\n"
                 + constants + function(self.source, "bool PolicyFor(")
                 + function(self.source, "bool LimitDescriptorRights(")
                 + function(self.source, "bool RemoveAllRights(") + NATIVE_CASES)


FAKE = r"""
#include <cassert>
#include <optional>
#include <sstream>
#include <string>
#include <sys/types.h>
#include <vector>
#define LOG(level) std::ostringstream()
#define PLOG(level) LOG(level)
#define VLOG(level) LOG(level)
struct PolicyStop {};
#define PCHECK(condition) if (!(condition)) throw PolicyStop{}; else LOG(0)
namespace base::freebsd {
enum class DescriptorKind { kReadOnlyFile, kWritableFile, kSocket, kDirectory };
int fail_limit = -1, fail_removal = -1, removed = 0;
bool Confining() { return true; }
bool ReceiveSideLimits() { return true; }
std::string NumberToString(pid_t pid) { return std::to_string(pid); }
std::optional<DescriptorKind> DescriptorKindOf(int fd, std::string*) {
  if (fd == 7) return DescriptorKind::kDirectory;
  if (fd == 8) return std::nullopt;
  if (fd == 9) return DescriptorKind::kWritableFile;
  return DescriptorKind::kReadOnlyFile;
}
bool LimitDescriptorRights(int fd, DescriptorKind) { return fd != fail_limit; }
bool RemoveAllRights(int fd) { ++removed; return fd != fail_removal; }
struct PlatformThread { static const char* GetName() { return "test"; } };
bool FirstTime(std::string) { return false; }
std::string ReturnAddresses(int, int) { return {}; }
"""

TRANSPORT = r"""
}
struct PlatformHandle {
  int fd;
  bool is_valid_fd() const { return fd >= 0; }
  PlatformHandle GetFD() const { return *this; }
  int get() const { return fd; }
};
struct Peer { int Pid() const { return 42; } } remote_process_;
int queued = 0;
bool transmit(bool beryllium_to_confined_pid, bool beryllium_peer_confined_,
              std::vector<PlatformHandle> platform_handles) {
"""

CASES = r"""
  ++queued;
  return true;
}
int main() {
  using namespace base::freebsd;
  for (bool direct : {true, false}) {
    queued = removed = 0;
    fail_limit = fail_removal = -1;
    assert(transmit(direct, !direct, {{3}, {9}}) && removed == 0);
    assert(transmit(direct, !direct, {{7}, {8}}) && removed == 2);
    fail_limit = 4;
    assert(transmit(direct, !direct, {{4}}) && removed == 3);
    for (int fd : {4, 7, 8}) {
      fail_removal = fd;
      assert(!transmit(direct, !direct, {{3}, {fd}, {9}}));
      assert(queued == 3);
      try { LimitReceivedDescriptor(fd); assert(false); } catch (PolicyStop&) {}
    }
    fail_removal = 4;
    try { LimitCreatedSocketPair("test", 3, 4); assert(false); } catch (PolicyStop&) {}
    assert(transmit(false, false, {{4}}));
    fail_removal = -1;
    LimitCreatedSocketPair("test", 3, 4);
    LimitReceivedDescriptor(4);
    LimitReceivedDescriptor(8);
  }
}
"""

NATIVE = r"""
#include <sys/types.h>
#include <sys/capsicum.h>
#include <sys/filio.h>
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <unistd.h>
"""

NATIVE_CASES = r"""
int main() {
  FILE* file = tmpfile();
  assert(file);
  int fd = fileno(file);
  assert(write(fd, "a", 1) == 1);
  assert(LimitDescriptorRights(fd, DescriptorKind::kReadOnlyFile));
  assert(cap_enter() == 0);
  u_int mode = 0;
  assert(cap_getmode(&mode) == 0 && mode != 0);
  char byte = 0;
  assert(pread(fd, &byte, 1, 0) == 1 && byte == 'a');
  cap_rights_t actual, expected;
  assert(cap_rights_get(fd, &actual) == 0);
  cap_rights_init(&expected, CAP_PREAD, CAP_MMAP_R, CAP_FSTAT, CAP_FCNTL);
  assert(cap_rights_contains(&expected, &actual));
  errno = 0;
  assert(write(fd, "b", 1) == -1 && errno == ENOTCAPABLE);
  assert(RemoveAllRights(fd));
  cap_rights_init(&expected);
  assert(cap_rights_get(fd, &actual) == 0 && cap_rights_contains(&expected, &actual));
  fclose(file);
}
"""
