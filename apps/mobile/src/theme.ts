export const colors = {
  forest: "#173B32",
  forestDeep: "#102B25",
  cream: "#FFF7E9",
  ivory: "#F8F5ED",
  accent: "#F28C45",
  accentDark: "#DE7730",
  accentSoft: "#FBE3CE",
  gold: "#F4C76B",
  goldSoft: "#FBEDCC",
  ink: "#252A28",
  muted: "#6F7672",
  line: "#E4DECD",
  white: "#FFFFFF",
  danger: "#B42318",
  success: "#067647",
};

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  xxl: 32,
};

export const radius = { sm: 10, md: 16, lg: 22, pill: 999 };

export const type = {
  display: { fontSize: 30, fontWeight: "700" as const, color: colors.forestDeep },
  title: { fontSize: 20, fontWeight: "700" as const, color: colors.forestDeep },
  body: { fontSize: 15, color: colors.ink, lineHeight: 22 },
  small: { fontSize: 13, color: colors.muted },
  tiny: { fontSize: 11, color: colors.muted, letterSpacing: 0.6, textTransform: "uppercase" as const },
};
