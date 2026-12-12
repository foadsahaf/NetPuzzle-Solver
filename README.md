# 🧩 NetPuzzle Solver

\<p align="center">   \<b>An AI-based NetPuzzle 11 Solver using BFS, DFS, A\* and AC-3\</b> \</p>

\<p align="center">   \<img src="[https://img.shields.io/badge/Python-3.x-blue?logo=python&logoColor=white](https://img.shields.io/badge/Python-3.x-blue?logo=python\&logoColor=white)" />   \<img src="[https://img.shields.io/badge/Pygame-Game%20Interface-green](https://img.shields.io/badge/Pygame-Game%20Interface-green)" />   \<img src="[https://img.shields.io/badge/AI-Search%20Algorithms-purple](https://img.shields.io/badge/AI-Search%20Algorithms-purple)" />   \<img src="[https://img.shields.io/badge/Project-University-orange](https://img.shields.io/badge/Project-University-orange)" /> \</p>

\<p align="center">   \<a href="README.fa.md">🇮🇷 فارسی\</a> | 🇬🇧 English \</p>

---

## 📌 About The Project

**NetPuzzle Solver** is an Artificial Intelligence project that solves the **NetPuzzle 11×11 game** using different AI search algorithms.

The project is written in Python and uses Pygame to create an interactive graphical interface.

Users can play the puzzle manually or let AI algorithms solve it automatically.

The main goal of this project is to explore different search algorithms and compare their performance when solving the same puzzle.

## ✨ Features

- 🎮 **Interactive GUI:** Play the game using a graphical interface built with Pygame.
- 🧠 **Multiple AI Algorithms:** Solve the puzzle using BFS, DFS, and A\*.
- 🔗 **AC-3 Algorithm:** Use constraint propagation alongside the search process.
- 📊 **Performance Charts:** View and compare algorithm performance through interactive charts.
- ⏱️ **Execution Time:** Measure how long each algorithm takes to solve the puzzle.
- 💾 **Load and Save:** Load puzzle files and save solved puzzles.
- 🕹️ **Manual Gameplay:** Play the puzzle yourself by rotating tiles.
- ⚡ **Run All & Compare:** Run all three algorithms and compare their results.

## 🖼️ Screenshots

### 🎮 Main Game Interface

<p align="center">
  <img src="assets/netpuzzle-overview.png" width="900">
</p>



### 📊 Algorithm Performance Comparison

The application provides visual charts to compare the performance of BFS, DFS, and A\*.

Users can explore different metrics, including:

- Generated Nodes
- Visited Nodes
- Expanded Nodes
- Execution Time
- Memory Usage
- CPU Usage
- Search Depth
- Frontier Size
- Iterations
- Solution Path

## 🧠 Algorithms

This project uses three main search algorithms and the AC-3 constraint propagation technique.

| Algorithm                      | Description                                                        |
| ------------------------------ | ------------------------------------------------------------------ |
| **BFS (Breadth-First Search)** | Explores the search space level by level.                          |
| **DFS (Depth-First Search)**   | Explores one path deeply before trying another.                    |
| *A (A-Star)*\*                 | Uses a heuristic to find a promising path to the solution.         |
| **AC-3**                       | Reduces possible values by checking constraints between variables. |

These algorithms help us study different ways of solving the same puzzle and compare their performance.

## 📊 Performance Analysis

One of the main features of this project is its visual performance analysis.

The application provides three performance charts for comparing BFS, DFS, and A\*.

Some of the available metrics include:

| Metric          | Description                             |
| --------------- | --------------------------------------- |
| Generated Nodes | Number of generated search nodes        |
| Visited Nodes   | Number of visited nodes                 |
| Expanded Nodes  | Number of expanded nodes                |
| Execution Time  | Time taken to solve the puzzle          |
| Memory Usage    | Memory used during the search           |
| CPU Usage       | CPU usage during execution              |
| Search Depth    | Depth reached during the search         |
| Frontier Size   | Number of states waiting to be explored |
| Iterations      | Number of search iterations             |
| Solution Path   | Information about the solution path     |

Users can also run all three algorithms and compare their results.

## 🖥️ Graphical User Interface

The graphical interface is built using **Pygame**.

By running `gui.py`, users can:

- View and interact with the puzzle board.
- Rotate tiles clockwise or counterclockwise.
- Play the game manually.
- Select an AI algorithm.
- Let the selected algorithm solve the puzzle.
- Run all algorithms and compare their performance.
- View charts and algorithm statistics.
- Load and save puzzle files.

## 🛠️ Technologies Used

| Technology | Purpose                    |
| ---------- | -------------------------- |
| Python     | Main programming language  |
| Pygame     | Graphical user interface   |
| BFS        | Search algorithm           |
| DFS        | Search algorithm           |
| A\*        | Heuristic search algorithm |
| AC-3       | Constraint propagation     |

## 🚀 Installation & Setup

Follow these steps to run the project on your computer.

### 1. Clone the repository

```bash
git clone https://github.com/foadsahaf/NetPuzzle-Solver.git
```

### 2. Open the project folder

```bash
cd NetPuzzle-Solver
```

### 3. Install the required library

```bash
pip install pygame
```

### 4. Run the application

```bash
python gui.py
```

That's it! You can now enjoy the game and test the AI algorithms. 🎉

## 📂 Project Structure

```text
NetPuzzle-Solver/
│
├── algorithms/
│   ├── __init__.py
│   ├── astar.py
│   ├── bfs.py
│   └── dfs.py
│
├── samples/
│   ├── sample1.sav
│   ├── sample2.sav
│   ├── sample3.sav
│   ├── sample4.sav
│   └── sample5.sav
│
├── assets/
│   └── netpuzzle-overview.png
│
├── gui.py
├── puzzle.py
├── solve_runner.py
├── verify.py
│
└── README.md
```

## 🎯 Project Goals

The main goals of this project are:

- Understanding how AI search algorithms work.
- Applying BFS, DFS, and A\* to a real puzzle.
- Exploring the use of AC-3 in constraint-based problem solving.
- Comparing the performance of different algorithms.
- Building an interactive game using Python and Pygame.

## 🎓 University Project

This project was developed as part of an **Artificial Intelligence course**.

It provides practical experience with search algorithms, constraint satisfaction, problem-solving techniques, and graphical programming.

👨‍💻 Contributors

This project was developed as a university team project by:

<table>   <tr>     <td align="center">       <a href="https://github.com/ParniaBaboosi">         <b>Parnia Baboosi</b>       </a>       <br />       <a href="https://github.com/ParniaBaboosi">         GitHub Profile       </a>     </td>     <td align="center">       <a href="https://github.com/foadsahaf">         <b>Foad Sahaf</b>       </a>       <br />       <a href="https://github.com/foadsahaf">         GitHub Profile       </a>     </td>   </tr> </table>

<p align="center">
  ⭐ If you find this project interesting, consider giving it a star!
</p>

<p align="center">
  <b>Made with Python, Pygame, and a little bit of AI magic. 🧩</b>
</p>
