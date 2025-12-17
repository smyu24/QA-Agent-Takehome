from graph.workflow import build_graph

def visualize():
    graph = build_graph()

    g = graph.get_graph()

    # PNG
    png_bytes = g.draw_mermaid_png()
    with open("workflow.png", "wb") as f:
        f.write(png_bytes)

    print("workflow.png generated")

if __name__ == "__main__":
    visualize()
