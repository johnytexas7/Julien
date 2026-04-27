import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SplashScreen } from "./SplashScreen";
import { JULIEN_MARK, Windmark } from "./Windmark";

describe("Windmark", () => {
  it("renders the image-based logo with an accessible title", () => {
    const { container } = render(<Windmark title="Julien.IA" />);

    expect(screen.getByRole("img", { name: "Julien.IA" })).toBeInTheDocument();
    const image = container.querySelector('[data-part="windmark-image"]');
    expect(image).not.toBeNull();
    expect(image).toHaveAttribute("src", JULIEN_MARK.uiPath);
  });

  it("applies size classes and spinning animation class to the logo image", () => {
    const { container } = render(<Windmark size="lg" spinning />);

    expect(container.firstElementChild).toHaveClass("h-14", "w-14");
    expect(container.querySelector('[data-part="windmark-image"]')).toHaveClass("wind-loader");
  });

  it("does not reuse the small image asset in the splash screen", () => {
    render(<SplashScreen visible onDone={() => undefined} durationMs={100000} />);

    expect(screen.queryByTestId("splash-logo")).not.toBeInTheDocument();
  });

  it("renders the splash as an immediately visible vector windmark", () => {
    render(<SplashScreen visible onDone={() => undefined} durationMs={100000} />);

    expect(screen.queryByTestId("splash-logo")).not.toBeInTheDocument();
    expect(screen.getByTestId("splash-anchor")).toBeInTheDocument();
    expect(screen.getByTestId("splash-vector")).toBeInTheDocument();
    expect(screen.getByTestId("splash-foot")).toBeInTheDocument();
    expect(screen.getByTestId("splash-stem")).toBeInTheDocument();
    expect(screen.getByTestId("splash-rotor")).toBeInTheDocument();
    expect(screen.getAllByTestId("splash-blade")).toHaveLength(3);
    expect(screen.getAllByTestId("splash-blade-loop")).toHaveLength(3);
  });

  it("pins splash SVG rotations to the windmark center for Chromium-based runtimes", () => {
    render(<SplashScreen visible onDone={() => undefined} durationMs={100000} />);

    const blades = screen.getAllByTestId("splash-blade");
    const rotorGroup = screen.getByTestId("splash-rotor").closest("g");

    expect(rotorGroup).toHaveStyle({
      transformBox: "view-box",
      transformOrigin: "80px 80px",
    });

    for (const blade of blades) {
      expect(blade).toHaveStyle({
        transformBox: "view-box",
        transformOrigin: "80px 80px",
      });
    }
  });
});
