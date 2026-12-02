{
  nixpkgs-26_11,
  nixpkgs-pr-angr,
  pwndbg,
  system,
}:

[
  (import ./angr.nix { inherit nixpkgs-pr-angr; })
  (_: _: { inherit (nixpkgs-26_11.legacyPackages.${system}) kuna; })
  (import ./novnc)
  (import ./opencode.nix)
  (import ./sage.nix)
  (import ./pwndbg.nix { inherit pwndbg system; })
]
