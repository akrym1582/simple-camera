#pragma once

#include <filesystem>
#include <span>
#include <system_error>

namespace kidscam {

struct PublishedPhoto {
    std::filesystem::path path;
    // A nonzero error means the name exists but durability is unknown.
    // Do not repeat capture or allocate a second name.
    std::error_code syncError;
};

// Throws only before publication. An empty filename requests automatic numbering.
[[nodiscard]] PublishedPhoto savePhoto(const std::filesystem::path &directory,
                                       const std::filesystem::path &filename,
                                       std::span<const unsigned char> jpeg);

} // namespace kidscam
