# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the service gate after the Helium and Beryllium series.

Supply validity, scheme and locality as separate inputs. GURL parsing and
Chromium's localhost classification are outside the scope of this test.
"""

import unittest

from policy_fixture import applied, exercise, function


class ServicePolicy(unittest.TestCase):
    def test_scheme_and_consent_are_both_required(self):
        source, header = applied("components/helium_services/helium_services_helpers.cc",
                                 "components/helium_services/helium_services_helpers.h")
        self.assertIn('kHeliumDefaultOrigin[] = "";', header)
        self.assertIn('kHeliumDefaultPushServer[] = "";', header)
        exercise(FIXTURE + function(source, "std::optional<GURL> GetValidUserOverridenURL(std::")
                 + function(source, "std::optional<GURL> GetValidUserOverridenURL(const Pref")
                 + function(source, "bool ShouldAccessServices(") + CASES)


FIXTURE = r"""
#include <cassert>
#include <optional>
#include <string_view>

namespace url {
constexpr auto kHttpsScheme = "https", kHttpScheme = "http";
}
constexpr auto kHeliumDefaultOrigin = "";
bool valid, local;
struct GURL {
  std::string_view scheme;
  explicit GURL(std::string_view s) : scheme(s) {}
  bool is_valid() const { return valid && !scheme.empty(); }
  bool SchemeIs(std::string_view s) const { return s == scheme; }
};
namespace net { bool IsLocalhost(const GURL&) { return local; } }
namespace prefs { enum Key { kHeliumServicesOrigin, kHeliumServicesEnabled,
                             kHeliumServicesConsented }; }
struct PrefService {
  std::string_view scheme;
  bool enabled, consented;
  std::string_view GetString(prefs::Key key) const {
    assert(key == prefs::kHeliumServicesOrigin);
    return scheme;
  }
  bool GetBoolean(prefs::Key key) const {
    return key == prefs::kHeliumServicesEnabled ? enabled : consented;
  }
};
"""

CASES = r"""
int main() {
  for (std::string_view scheme : {"", "https", "http", "ftp", "file", "ws", "wss"}) {
    for (unsigned bits = 0; bits < 16; ++bits) {
      valid = bits & 1;
      local = bits & 2;
      PrefService settings{scheme, bool(bits & 4), bool(bits & 8)};
      bool allowed = valid && (scheme == "https" || (scheme == "http" && local));
      assert(GetValidUserOverridenURL(settings).has_value() == allowed);
      assert(ShouldAccessServices(settings) ==
             (allowed && settings.enabled && settings.consented));
    }
  }
}
"""
