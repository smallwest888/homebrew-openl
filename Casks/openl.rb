cask "openl" do
  arch arm: "arm64", intel: "x86_64"

  version "0.1.23"
  sha256 arm:   "378a931f1c9220e5c4c1131b0347cf9033711d5dffa368b87eeb8519764cb469",
         intel: "8aa0e61e490743a44aa6f7f42bbb9440743f55a1c648ac2e981b0fa97a08b247"

  url "https://github.com/smallwest888/homebrew-openl/releases/download/v#{version}/OpenL-#{version}-#{arch}.dmg"
  name "OpenL"
  desc "Open-source translation app"
  homepage "https://openl.work/"

  app "OpenL.app"
end
